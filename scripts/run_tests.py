"""CLI multiplataforma para execução padronizada de testes e lint no Elos.

Uso rápido:
    python scripts/run_tests.py                   # Executa toda a suíte
    python scripts/run_tests.py --suite unit      # Apenas testes unitários
    python scripts/run_tests.py --suite integration
    python scripts/run_tests.py --suite e2e
    python scripts/run_tests.py --ci              # Ruff + Pytest + Coverage XML
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Optional, Sequence

PROJECT_ROOT = Path(__file__).resolve().parent.parent

SUITE_MARKERS: Dict[str, Optional[str]] = {
    "all": None,
    "unit": "unit",
    "integration": "integration",
    "e2e": "e2e",
}


def find_project_python(root: Path = PROJECT_ROOT) -> str:
    """Retorna o executável Python do virtualenv do projeto se disponível."""
    if sys.prefix != sys.base_prefix:
        return sys.executable

    candidates = [
        root / "venv" / "bin" / "python",
        root / "venv" / "Scripts" / "python.exe",
        root / ".venv" / "bin" / "python",
        root / ".venv" / "Scripts" / "python.exe",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    return sys.executable


def find_ruff_command(python_exe: str) -> List[str]:
    """Resolve o comando `ruff` no mesmo ambiente do Python selecionado."""
    py_path = Path(python_exe)
    for name in ("ruff", "ruff.exe"):
        sibling = py_path.parent / name
        if sibling.is_file():
            return [str(sibling)]
    return [python_exe, "-m", "ruff"]


def build_test_env(base_env: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    """Prepara variáveis determinísticas e seguras para execução de testes."""
    env = dict(os.environ if base_env is None else base_env)
    env["SECRET_KEY"] = env.get("SECRET_KEY", "elos-local-test-secret-key")
    env["FLASK_DEBUG"] = "False"
    env["IS_PRODUCTION"] = "False"
    env["PYTHONUNBUFFERED"] = "1"
    return env


def build_pytest_command(
    python_exe: str,
    suite: str = "all",
    keyword: Optional[str] = None,
    cov: bool = False,
    cov_xml: bool = False,
    verbose: bool = False,
    extra_args: Optional[Sequence[str]] = None,
) -> List[str]:
    """Monta a lista de argumentos do pytest."""
    if suite not in SUITE_MARKERS:
        raise ValueError(f"Suíte inválida: {suite!r}. Opções válidas: {', '.join(SUITE_MARKERS)}")

    cmd: List[str] = [python_exe, "-m", "pytest"]

    marker = SUITE_MARKERS[suite]
    if marker:
        cmd.extend(["-m", marker])

    if keyword:
        cmd.extend(["-k", keyword])

    if verbose:
        cmd.append("-v")

    if cov or cov_xml:
        cmd.extend(["--cov=app", "--cov-report=term-missing"])
        if cov_xml:
            cmd.append("--cov-report=xml")

    if extra_args:
        cmd.extend(extra_args)

    return cmd


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Executor de testes e lint do Elos")
    parser.add_argument("--suite", choices=list(SUITE_MARKERS.keys()), default="all")
    parser.add_argument("-k", "--keyword", default=None)
    parser.add_argument("--cov", action="store_true", help="Ativar relatório de cobertura")
    parser.add_argument("--ci", action="store_true", help="Executar pipeline completo de CI (ruff + pytest + coverage)")
    parser.add_argument("-v", "--verbose", action="store_true")
    args, unknown = parser.parse_known_args(argv)

    python_exe = find_project_python()
    env = build_test_env()

    if args.ci:
        ruff_cmd = find_ruff_command(python_exe) + ["check", "."]
        print(f"==> Executando lint: {' '.join(ruff_cmd)}")
        ruff_res = subprocess.run(ruff_cmd, cwd=PROJECT_ROOT, env=env)
        if ruff_res.returncode != 0:
            return ruff_res.returncode

    pytest_cmd = build_pytest_command(
        python_exe=python_exe,
        suite=args.suite,
        keyword=args.keyword,
        cov=args.cov or args.ci,
        cov_xml=args.ci,
        verbose=args.verbose,
        extra_args=unknown,
    )
    print(f"==> Executando testes: {' '.join(pytest_cmd)}")
    pytest_res = subprocess.run(pytest_cmd, cwd=PROJECT_ROOT, env=env)
    return pytest_res.returncode


if __name__ == "__main__":
    raise SystemExit(main())
