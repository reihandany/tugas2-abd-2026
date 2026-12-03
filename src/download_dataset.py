from pathlib import Path
import requests

URL = "https://huggingface.co/datasets/311-data/2024/resolve/main/2024.parquet"
OUTPUT_PATH = Path("data/raw/2024.parquet")
CHUNK_SIZE = 1024 * 1024


def download_dataset() -> None:
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)

    print("Mengunduh dataset LA 311 2024...")
    print(f"Sumber : {URL}")
    print(f"Tujuan : {OUTPUT_PATH}")

    try:
        with requests.get(URL, stream=True, timeout=(30, 120)) as response:
            response.raise_for_status()
            total_bytes = int(response.headers.get("content-length", 0))
            downloaded_bytes = 0

            with OUTPUT_PATH.open("wb") as file:
                for chunk in response.iter_content(chunk_size=CHUNK_SIZE):
                    if chunk:
                        file.write(chunk)
                        downloaded_bytes += len(chunk)

                        if total_bytes:
                            percent = downloaded_bytes / total_bytes * 100
                            print(
                                f"\rProgress: {percent:6.2f}% "
                                f"({downloaded_bytes / (1024 * 1024):.1f} MB)",
                                end="",
                                flush=True,
                            )
                        else:
                            print(
                                f"\rTerunduh: {downloaded_bytes / (1024 * 1024):.1f} MB",
                                end="",
                                flush=True,
                            )

        print(f"\n\nDataset berhasil diunduh: {OUTPUT_PATH}")
        print(f"Ukuran file: {OUTPUT_PATH.stat().st_size / (1024 * 1024):.2f} MB")

    except requests.RequestException as error:
        # Hapus file parsial agar tidak keliru dianggap sebagai dataset lengkap.
        if OUTPUT_PATH.exists():
            OUTPUT_PATH.unlink()
        raise SystemExit(f"\nGagal mengunduh dataset: {error}") from error


if __name__ == "__main__":
    download_dataset()
