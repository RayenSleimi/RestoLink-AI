"""Prepare a private working copy of the Power BI project with this machine's data path."""
import json
import os
from pathlib import Path
from zipfile import ZipFile

folder = Path(__file__).resolve().parent
data = folder.parent / "Donnees"
local = folder / "local"
entry = local / "RestoLink_AI.pbip"
model = local / "RestoLink_AI.SemanticModel" / "model.bim"

if not (data / "Sources" / "commandes_brutes.csv").is_file():
    raise SystemExit("Extract the complete repository before running this script.")
if not local.exists():
    with ZipFile(folder / "RestoLink_PBIP.zip") as project:
        project.extractall(local)
    metadata = json.loads(model.read_text(encoding="utf-8-sig"))
    parameter = next(e for e in metadata["model"]["expressions"] if e["name"] == "pDossier")
    parameter["expression"] = '"' + str(data).replace('"', '""') + '" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]'
    model.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
elif not (entry.exists() and model.exists()):
    raise SystemExit("Back up the incomplete PowerBI/local folder and move it aside, then retry.")
else:
    print("Reusing your local project without overwriting edits. If moved, update pDossier to", data)
print("Open", entry, "and select Home > Refresh.")
if os.name == "nt":
    os.startfile(str(entry))
