"""Project-file authorization scoped to a hosted article request."""

from contextlib import ExitStack, contextmanager
from contextvars import ContextVar
from pathlib import Path

from scitex_sdk import host
from scitex_sdk.files_below import exists_below

GUEST_PAPER_UNAVAILABLE = (
    "Paper manuscript unavailable. Guest access requires file permissions "
    "registered by the host."
)


class _ArticleAccess:
    def __init__(self, request, access):
        self.request = request
        self.access = access

    def project(self):
        context = getattr(self.request, "live_paper_context", None)
        if self.access is None:
            self.access = host.project_access(self.request, remember=False)
        project = getattr(context, "resource_root", None)
        if project is not None and Path(project).resolve() != self.access.root:
            raise host.AccessError("Paper resources are not in this project", 403)
        return self.access

    def resolve(self, path):
        access = self.project()
        context = getattr(self.request, "live_paper_context", None)
        try:
            relative = Path(path).relative_to(access.root)
        except ValueError:
            raise host.AccessError(
                "Paper resources are not in this project", 403
            ) from None
        if not relative.parts or ".." in relative.parts:
            raise host.AccessError("Paper resource path is invalid", 403)
        places = getattr(context, "file_places", ())
        if access.is_guest:
            # Only the host's registered policy can grant guest access.
            places = tuple(
                place for place in places
                if getattr(place, "members_only", None) is not False
            )
        return access, relative.as_posix(), places


_scope = ContextVar("live_paper_article_access", default=None)


@contextmanager
def article_file_scope(request, *, access=None):
    """Bind the host request during synchronous article reads."""
    if not host.is_hosted() or checks_project_files():
        yield False
        return
    token = _scope.set(_ArticleAccess(request, access))
    try:
        yield True
    finally:
        _scope.reset(token)


def checks_project_files():
    return _scope.get() is not None


def project_root():
    """The authorized project root inside a hosted article request."""
    return _scope.get().project().root


def may_read_file(path):
    scope = _scope.get()
    if scope is None:
        return True
    access, relative, places = scope.resolve(path)
    allows = getattr(host, "may_open_project_file", None)
    if allows is None:
        raise host.CapabilityUnavailable(
            "Project file authorization requires SciTeX SDK 0.5.44"
        )
    return allows(access, relative, places=places) is True


def may_read_bundle_member(path):
    """Preserve the structural refusal for required files for project members."""
    if may_read_file(path):
        return True
    access, relative, _ = _scope.get().resolve(path)
    if access.audience_known and not access.is_guest:
        # This only checks directory entries. Guest denials stay indistinguishable
        # from absent files, and any read still goes through the SDK opener.
        exists_below(access.root, relative)
    return False


def is_article_guest():
    """Whether the active host request is an invited project guest."""
    scope = _scope.get()
    return scope is not None and scope.project().is_guest


def manuscript_unavailable():
    """A public reason for a manuscript that could not be opened."""
    if is_article_guest():
        return GUEST_PAPER_UNAVAILABLE
    return "Paper manuscript not found"


@contextmanager
def open_article_file(path):
    """Yield the SDK-authorized stream for the actual project file."""
    scope = _scope.get()
    if scope is None:
        with Path(path).open("rb") as stream:
            yield stream
        return
    if not may_read_file(path):
        raise FileNotFoundError("Paper resource is not accessible")
    access, relative, places = scope.resolve(path)
    opener = getattr(host, "open_project_file", None)
    if opener is None:
        raise host.CapabilityUnavailable(
            "Project file authorization requires SciTeX SDK 0.5.44"
        )
    with ExitStack() as stack:
        try:
            stream = stack.enter_context(opener(access, relative, places=places))
        except host.ProjectNotFound:
            raise FileNotFoundError("Paper resource is not accessible") from None
        yield stream


class ProjectFileStream:
    """Keep the SDK context alive through FileResponse's last read."""

    def __init__(self, path):
        with ExitStack() as stack:
            self.stream = stack.enter_context(open_article_file(path))
            self._stack = stack.pop_all()

    def __getattr__(self, name):
        return getattr(self.stream, name)

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        self.close()

    def close(self):
        self._stack.close()
