"""Command line interface."""

from __future__ import annotations

import argparse
import json
import sys

from . import APP_NAME, __version__


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="slipsurfaceiq-pile",
        description="Pile foundation design: axial capacity, group action, settlement, "
                    "rock sockets, borehole envelopes, length and cost optimisation, soil "
                    "profiles from SPT records, and parametric / reliability studies. "
                    "Without a command it opens the desktop application.")
    parser.add_argument("--version", action="version", version=f"{APP_NAME} {__version__}")
    # Running the program with no subcommand opens the desktop application,
    # so the top level carries that subcommand's defaults.
    parser.set_defaults(lang="tr", no_splash=False)
    sub = parser.add_subparsers(dest="command")

    gui = sub.add_parser("gui", help="open the native desktop application")
    gui.add_argument("--lang", default="tr", choices=["en", "tr"])
    gui.add_argument("--no-splash", action="store_true")

    run = sub.add_parser("run", help="analyse a project file and print the results")
    run.add_argument("project", help="path to a project file (.json)")
    run.add_argument("-o", "--out", default=None,
                     help="write a report here (.pdf / .html / .docx)")
    run.add_argument("--lang", default="en", choices=["en", "tr"])
    run.add_argument("--socket", action="store_true",
                     help="analyse the rock socket of the project as well")

    socket = sub.add_parser("socket", help="analyse the rock socket of a project file")
    socket.add_argument("project", help="path to a project file (.json)")
    socket.add_argument("-o", "--out", default=None,
                        help="write a report here (.pdf / .html / .docx)")
    socket.add_argument("--lang", default="en", choices=["en", "tr"])

    holes = sub.add_parser("boreholes",
                           help="analyse every borehole log of a project file and their envelope")
    holes.add_argument("project", help="path to a project file (.json)")
    holes.add_argument("-o", "--out", default=None, help="write the report here (.pdf / .docx / .html)")
    holes.add_argument("--lang", default="en", choices=["en", "tr"])

    spt = sub.add_parser("spt", help="derive the soil profile from the SPT records of a project")
    spt.add_argument("project", help="path to a project file (.json)")
    spt.add_argument("-o", "--out", default=None,
                     help="write the report (SPT interpretation and pile check) here")
    spt.add_argument("--lang", default="en", choices=["en", "tr"])

    opt = sub.add_parser("optimize", help="shortest safe length, or lowest-cost length and diameter")
    opt.add_argument("project", help="path to a project file (.json)")
    opt.add_argument("--cost", action="store_true", help="optimise length and diameter for cost")
    opt.add_argument("--boreholes", action="store_true",
                     help="check every design against the borehole envelope")
    opt.add_argument("-o", "--out", default=None, help="write the report here (.pdf / .docx / .html)")
    opt.add_argument("--lang", default="en", choices=["en", "tr"])

    study = sub.add_parser("study", help="run the study defined in a project file")
    study.add_argument("project", help="path to a project file (.json)")
    study.add_argument("-o", "--out", default=None, help="write the samples here (.csv / .xlsx)")
    study.add_argument("--lang", default="en", choices=["en", "tr"])

    example = sub.add_parser("example", help="write a starter project file")
    example.add_argument("-o", "--out", default="project.json")

    args = parser.parse_args(argv)
    command = args.command or "gui"
    try:
        return _dispatch(command, args)
    except (ValueError, RuntimeError, OSError) as exc:
        # The analysis refuses impossible input with a sentence worth reading
        # (a pile below the profile, a clay with no cu, an unreadable project
        # file). A traceback would bury it, so only unexpected failures keep
        # theirs.
        print(f"{APP_NAME}: {exc}", file=sys.stderr)
        return 1


def _example_study(values: dict) -> list:
    """Two study variables for the starter project, so `study` has something to do."""
    clay = values["soil_profile"][1]
    return [
        {"path": "loading.Q", "label": "Actions · Q", "mode": "dist", "dist": "lognormal",
         "mean": values["Q"], "cov": 0.15, "min": 0, "max": 0, "n_points": 5},
        {"path": "soil_profile.1.cu", "label": "Soft clay · cu", "mode": "dist",
         "dist": "lognormal", "mean": clay["cu"], "cov": 0.25, "min": 0, "max": 0,
         "n_points": 5},
    ]


def _report(session, out: str, target: str = "analysis") -> None:
    """The report, in the format the extension names (PDF when it names none)."""
    fmt = out.lower().rsplit(".", 1)[-1]
    print(session.report(fmt if fmt in ("pdf", "html", "docx") else "pdf", out, target=target))


def _dispatch(command: str, args) -> int:
    """Runs one command; raises on anything that goes wrong."""
    if command == "gui":
        from slipsurface.desktop import main as desktop_main
        options = ["--lang", args.lang] + (["--no-splash"] if args.no_splash else [])
        return desktop_main(options)


    if command == "example":
        from .session import Session
        session = Session()
        values = session.meta()["defaults"]
        values["study_variables"] = _example_study(values)
        with open(args.out, "w", encoding="utf-8") as fh:
            json.dump(session.project_file(values), fh, indent=2, ensure_ascii=False)
        print(args.out)
        return 0

    with open(args.project, encoding="utf-8") as fh:
        data = json.load(fh)

    from .session import Session
    session = Session(lang=args.lang)
    values = session.load_project(data)["values"]

    if command == "run":
        print(session.analyse(values)["text"])
        if args.socket:
            print()
            print(session.analyse_socket(values)["text"])
        if args.out:
            _report(session, args.out)
        return 0

    if command == "boreholes":
        print(session.analyse_boreholes(values)["text"])
        if args.out:
            _report(session, args.out, "boreholes")
        return 0

    if command == "spt":
        print(session.derive_spt(values)["text"])
        if args.out:
            _report(session, args.out, "spt")
        return 0

    if command == "optimize":
        values = dict(values, opt_mode="cost" if args.cost else "length",
                      opt_use_boreholes=args.boreholes)
        print(session.optimise(values)["text"])
        if args.out:
            _report(session, args.out, "optimizer")
        return 0

    if command == "socket":
        print(session.analyse_socket(values)["text"])
        if args.out:
            _report(session, args.out)
        return 0

    # A study: analyse the pile first, so the report and the figures have
    # something to sit beside, then sample.
    session.analyse(values)

    def progress(done: int, total: int) -> None:
        print(f"\r{done} / {total}", end="", file=sys.stderr, flush=True)

    payload = session.run_study(values, progress=progress)
    print("", file=sys.stderr)
    print(payload["text"])
    if args.out:
        kind = "xlsx" if args.out.lower().endswith(".xlsx") else "csv"
        print(session.export_study(kind, args.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
