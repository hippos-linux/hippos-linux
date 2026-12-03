#!/usr/bin/env python3
# Writes the boot partition's devices/ folder and the Tools partition's "HippOS Setup.html" for one chip.
#   generate-setup.py <boot loader package dir> <device tree dir> <hippos-panel-import> <output dir>
# The package dir holds the chip's handhelds.json, devices-README.txt, boot.cmd and optional stock-trees/.
# The device tree dir is the built kernel's .dtb files; output gets devices/ and tools/.
import base64
import collections
import importlib.machinery
import importlib.util
import json
import pathlib
import re
import shutil
import sys

import libfdt

SETUP_PAGE = pathlib.Path(__file__).resolve().parent / "setup" / "HippOS Setup.html"
AUTO_DEVICE_TREE = re.compile(r"setenv fdtfile (\S+\.dtb)")


def load_panel_import(path: pathlib.Path):
    loader = importlib.machinery.SourceFileLoader("hippos_panel_import", str(path))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(module)
    return module


def model(dtb: pathlib.Path) -> str:
    return libfdt.Fdt(dtb.read_bytes()).getprop(0, "model").as_str().strip()


def panel_label(dtb: pathlib.Path) -> str:
    name = model(dtb)
    return name if re.search(r"\d{4}", name) else f"{dtb.stem} ({name})"


def board_panels(panel_import, base: pathlib.Path, stock_trees: list[pathlib.Path],
                 accepted: set[pathlib.Path]) -> list[dict]:
    base_blob = base.read_bytes()
    by_overlay: dict[bytes, dict[str, list[str]]] = collections.defaultdict(lambda: {"models": [], "matchModels": []})
    for stock in stock_trees:
        try:
            overlay = panel_import.panel_overlay(stock.read_bytes(), base_blob)
        except SystemExit:
            continue
        accepted.add(stock)
        entry = by_overlay[overlay]
        for key, value in (("models", panel_label(stock)), ("matchModels", model(stock))):
            if value not in entry[key]:
                entry[key].append(value)
    if not by_overlay:
        raise SystemExit(f"no stock device tree converts for {base.name}")
    return [{"id": f"{base.stem}-panel{index}", **entry, "overlay": base64.b64encode(overlay).decode()}
            for index, (overlay, entry) in enumerate(by_overlay.items())]


def other_handheld_choices(handhelds: dict[str, str | None], boards: list[dict], auto_detected: set[str]) -> dict[str, str]:
    board_ids = {board["fdtfile"]: board["id"] for board in reversed(boards)}
    choices = {}
    for name, device_tree in handhelds.items():
        if device_tree is None:
            continue
        if device_tree in board_ids:
            choices[name] = board_ids[device_tree]
        elif device_tree in auto_detected:
            choices[name] = "auto"
        else:
            raise SystemExit(f"{name}: {device_tree} is neither in handhelds.json nor picked by boot.cmd")
    return choices


def setup_data(package: pathlib.Path, handhelds: dict, panel_import, device_trees: pathlib.Path) -> dict:
    boards = [dict(board) for board in handhelds["boards"]]
    auto_detected = set(AUTO_DEVICE_TREE.findall((package / "boot.cmd").read_text()))
    for device_tree in ({board["fdtfile"] for board in boards} | {dt for dt in panel_import.OTHER_HANDHELDS.values() if dt}
                        | auto_detected):
        if not (device_trees / device_tree).is_file():
            raise SystemExit(f"missing device tree {device_tree} in {device_trees}")
    stock_trees = sorted((package / "stock-trees").rglob("*.dtb"))
    accepted: set[pathlib.Path] = set()
    for board in boards:
        board.pop("deviceFile", None)
        if stock_trees and board["fdtfile"] in panel_import.WIRED_BASES:
            board["panels"] = board_panels(panel_import, device_trees / board["fdtfile"], stock_trees, accepted)
    panels = [panel for board in boards for panel in board.get("panels", [])]
    model_uses = collections.Counter(name for panel in panels for name in panel["matchModels"])
    for panel in panels:
        panel["matchModels"] = [name for name in panel["matchModels"] if model_uses[name] == 1]
    other = panel_import.OTHER_HANDHELDS
    return {
        "page": handhelds["page"],
        "autoDetected": handhelds["autoDetected"],
        "boards": boards,
        "wiredBoards": [board["id"] for board in boards if "panels" in board],
        "otherHandhelds": other_handheld_choices(other, boards, auto_detected),
        "unsupportedModels": sorted({name for name, device_tree in other.items() if device_tree is None} |
                                    {model(stock) for stock in stock_trees if stock not in accepted} - set(other)),
    }


def write_devices(package: pathlib.Path, handhelds: dict, out: pathlib.Path) -> None:
    out.mkdir(parents=True)
    listed = [board for board in handhelds["boards"] if board.get("deviceFile", True)]
    width = max(len(board["id"]) for board in listed) + len(".txt") + 2
    lines = []
    for board in listed:
        (out / f"{board['id']}.txt").write_text(f"fdtfile={board['fdtfile']}\n")
        label = board["name"] + (f" ({board['hint']})" if "hint" in board else "")
        lines.append(f"  {board['id'] + '.txt':<{width}}{label}")
    auto = handhelds["autoDetected"]
    readme = ((package / "devices-README.txt").read_text()
              .replace("@AUTO_DETECTED@", ", ".join(auto[:-1]) + " and " + auto[-1])
              .replace("@DEVICE_FILES@", "\n".join(lines)))
    (out / "README.txt").write_text(readme)


def main() -> None:
    package, device_trees, panel_import_path, output = map(pathlib.Path, sys.argv[1:5])
    handhelds = json.loads((package / "handhelds.json").read_text())
    panel_import = load_panel_import(panel_import_path)
    data = setup_data(package, handhelds, panel_import, device_trees)
    shutil.rmtree(output, ignore_errors=True)
    write_devices(package, handhelds, output / "devices")
    (output / "tools" / "setup").mkdir(parents=True)
    shutil.copy(SETUP_PAGE, output / "tools" / SETUP_PAGE.name)
    (output / "tools" / "setup" / "devices.js").write_text("window.HIPPOS_SETUP = " + json.dumps(data, indent=1) + ";\n")


if __name__ == "__main__":
    main()
