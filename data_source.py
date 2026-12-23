from pathlib import Path


def find_paysim_csv(project_dir: Path) -> Path:
    data_dir = project_dir / "data"
    paysim_path = data_dir / "paysim.csv"
    if paysim_path.is_file():
        return paysim_path

    sample_path = data_dir / "sample_paysim.csv"
    if sample_path.is_file():
        print("data/paysim.csv not found; using data/sample_paysim.csv.")
        return sample_path

    raise FileNotFoundError(
        f"PaySim CSV not found: {paysim_path} or {sample_path}"
    )
