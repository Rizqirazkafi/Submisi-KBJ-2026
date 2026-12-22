"""Regenerate all 8 PDF figures used in ../main.tex without leaving build artifacts."""

from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

FIG_DIR = Path(__file__).resolve().parent

TIKZ_SOURCES = [
    "fig_architecture_block.tex",
    "fig_h1_grid.tex",
    "fig_lambda_sensitivity.tex",
    "fig_layer_param_trajectories.tex",
    "fig_h1_runtime.tex",
    "fig_payload_curve.tex",
]

PYTHON_SOURCES = [
    "fig_worked_example.py",
    "fig_pareto_tradeoff.py",
]


def main() -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        for tex_name in TIKZ_SOURCES:
            tex_path = FIG_DIR / tex_name
            res = subprocess.run(
                ["pdflatex", "-interaction=nonstopmode", f"-output-directory={tmp}", str(tex_path)],
                cwd=FIG_DIR,
                capture_output=True,
                text=True,
                check=False,
            )
            built_pdf = tmp / f"{tex_path.stem}.pdf"
            if res.returncode != 0 or not built_pdf.exists():
                print(res.stdout[-1500:])
                raise RuntimeError(f"Failed compiling {tex_name}")
            shutil.copy2(built_pdf, FIG_DIR / f"{tex_path.stem}.pdf")
            print(f"[OK] {tex_name} -> {tex_path.stem}.pdf")

    for py_name in PYTHON_SOURCES:
        py_path = FIG_DIR / py_name
        subprocess.run([sys.executable, str(py_path)], cwd=FIG_DIR, check=True)
        print(f"[OK] {py_name} -> {py_path.stem}.pdf")


if __name__ == "__main__":
    main()
