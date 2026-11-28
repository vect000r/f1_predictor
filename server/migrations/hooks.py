from alembic.script.write_hooks import register


def strip_comment_lines(text: str) -> str:
    kept = [line for line in text.splitlines(keepends=True) if not line.lstrip().startswith("#")]
    return "".join(kept)


@register("strip_alembic_comments")
def strip_alembic_comments(filename: str, options: dict) -> None:
    with open(filename, encoding="utf-8") as revision_file:
        text = revision_file.read()
    with open(filename, "w", encoding="utf-8") as revision_file:
        revision_file.write(strip_comment_lines(text))
