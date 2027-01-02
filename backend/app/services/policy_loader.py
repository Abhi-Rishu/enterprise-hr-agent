import hashlib

from pathlib import Path

from pydantic import ValidationError

from backend.app.schemas.policy import (
    PolicyChunk,
    PolicyManifest,
    PolicyManifestEntry,
    PreparedPolicy,
)


CHUNK_SIZE = 1000

CHUNK_OVERLAP = 120

MAX_DOCUMENT_BYTES = 1024 * 1024


class PolicyLoadError(RuntimeError):

    """Raised when a policy document cannot be prepared."""


def load_manifest(
    directory: Path,
) -> PolicyManifest:

    manifest_path = (
        directory / "manifest.json"
    )

    if (
        manifest_path.is_symlink()
        or not manifest_path.is_file()
    ):

        raise PolicyLoadError(
            "Policy manifest not found or invalid."
        )

    try:

        content = manifest_path.read_bytes()

        if len(content) > MAX_DOCUMENT_BYTES:

            raise PolicyLoadError(
                "Policy manifest exceeds size limit."
            )

        return PolicyManifest.model_validate_json(
            content
        )

    except (
        OSError,
        ValidationError,
    ):

        raise PolicyLoadError(
            "Unable to load or validate policy manifest."
        ) from None


def load_document(
    directory: Path,
    metadata: PolicyManifestEntry,
) -> str:

    root = directory.resolve()

    path = root / metadata.source_name

    if (
        path.is_symlink()
        or not path.is_file()
        or path.resolve().parent != root
    ):

        raise PolicyLoadError(
            "Policy document not found or invalid."
        )

    try:

        if (
            path.stat().st_size
            > MAX_DOCUMENT_BYTES
        ):

            raise PolicyLoadError(
                "Policy document exceeds size limit."
            )

        document_bytes = path.read_bytes()

    except OSError:

        raise PolicyLoadError(
            "Unable to read policy document."
        ) from None

    if (
        len(document_bytes)
        > MAX_DOCUMENT_BYTES
    ):

        raise PolicyLoadError(
            "Policy document exceeds size limit."
        )

    checksum = hashlib.sha256(
        document_bytes
    ).hexdigest()

    if checksum != metadata.content_sha256:

        raise PolicyLoadError(
            "Policy document integrity check failed."
        )

    try:

        return document_bytes.decode("utf-8")

    except UnicodeDecodeError:

        raise PolicyLoadError(
            "Policy document must use UTF-8 encoding."
        ) from None


def parse_policy_sections(
    document: str,
    expected_title: str,
) -> list[tuple[str, str]]:

    lines = document.splitlines()

    if (
        not lines
        or lines[0].strip()
        != f"# {expected_title}"
    ):

        raise PolicyLoadError(
            "Policy document title does not match manifest."
        )

    sections = []

    seen_titles = set()

    current_title = None

    current_lines = []

    def save_section():

        if current_title is None:

            return

        content = "\n".join(
            current_lines
        ).strip()

        if not content:

            raise PolicyLoadError(
                "Policy section cannot be empty."
            )

        normalized_title = (
            current_title.casefold()
        )

        if normalized_title in seen_titles:

            raise PolicyLoadError(
                "Duplicate policy section title."
            )

        seen_titles.add(
            normalized_title
        )

        sections.append(
            (
                current_title,
                content,
            )
        )

    for line in lines[1:]:

        if line.startswith("## "):

            save_section()

            current_title = (
                line[3:].strip()
            )

            if (
                not current_title
                or len(current_title) > 255
            ):

                raise PolicyLoadError(
                    "Invalid policy section title."
                )

            current_lines = []

        elif current_title is not None:

            current_lines.append(line)

    save_section()

    if not sections:

        raise PolicyLoadError(
            "No policy sections were found."
        )

    return sections


def split_section(
    content: str,
) -> list[str]:

    content = content.strip()

    if not content:

        raise PolicyLoadError(
            "Cannot split empty policy content."
        )

    if len(content) <= CHUNK_SIZE:

        return [content]

    chunks = []

    start = 0

    while start < len(content):

        end = min(
            start + CHUNK_SIZE,
            len(content),
        )

        if end < len(content):

            search_start = (
                start + CHUNK_SIZE // 2
            )

            boundary = max(
                content.rfind(
                    " ",
                    search_start,
                    end,
                ),
                content.rfind(
                    "\n",
                    search_start,
                    end,
                ),
                content.rfind(
                    "\t",
                    search_start,
                    end,
                ),
            )

            if boundary >= search_start:

                end = boundary

        chunk = content[start:end].strip()

        if chunk:

            chunks.append(chunk)

        if end == len(content):

            break

        start = max(
            start + 1,
            end - CHUNK_OVERLAP,
        )

    return chunks


def prepare_policy(
    directory: Path,
    metadata: PolicyManifestEntry,
) -> PreparedPolicy:

    document = load_document(
        directory=directory,
        metadata=metadata,
    )

    sections = parse_policy_sections(
        document=document,
        expected_title=metadata.title,
    )

    chunks = []

    for section_title, content in sections:

        for chunk_content in split_section(content):

            chunks.append(
                PolicyChunk(
                    chunk_index=len(chunks),
                    section_title=section_title,
                    content=chunk_content,
                    page_number=None,
                )
            )

    return PreparedPolicy(
        metadata=metadata,
        chunks=tuple(chunks),
    )


def prepare_policy_documents(
    directory: Path,
) -> list[PreparedPolicy]:

    directory = directory.resolve()

    manifest = load_manifest(
        directory
    )

    return [

        prepare_policy(
            directory=directory,
            metadata=metadata,
        )

        for metadata in manifest.documents
    ]