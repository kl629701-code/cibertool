def write_report(db, path):
    lines = ["# Informe técnico CyberTool", ""]
    lines += [f"- {i['created']} [{i['kind']}] {i['name']}: {i['data']}" for i in db.items()]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
