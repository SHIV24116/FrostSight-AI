"""Render a standalone CloudFormation template using the tested Lambda source."""
from pathlib import Path
from textwrap import indent


def render():
    folder = Path(__file__).resolve().parent
    template = (folder / "template.yaml").read_text(encoding="utf-8")
    code = (folder / "ingest.py").read_text(encoding="utf-8")
    start = template.index("  ArtifactBucket:")
    template = template[:start] + template[template.index("  NotificationEmail:"):]
    start = template.index("        S3Bucket:")
    end = template.index("      Environment:", start)
    template = template[:start] + "        ZipFile: |\n" + indent(code.rstrip(), "          ") + "\n" + template[end:]
    return template.replace("Handler: ingest.handler", "Handler: index.handler")


if __name__ == "__main__":
    print(render())
