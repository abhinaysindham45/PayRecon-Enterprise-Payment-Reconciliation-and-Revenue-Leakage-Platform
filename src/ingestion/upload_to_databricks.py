
import argparse
import json
import logging
import subprocess
from pathlib import Path
import shutil

# --------------------------------------------------
# 1. PROJECT CONFIGURATION
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[3]
VALIDATED_DIR = PROJECT_ROOT / "PayRecon" / "data" / "validated"
REPORT_DIR = (PROJECT_ROOT / "PayRecon" / "logs" / "ingestion" / "reports")
LOG_DIR = PROJECT_ROOT / "PayRecon" / "logs" / "ingestion"

DATABRICKS_PROFILE = "PAYRECON"

VOLUME_PATH = (
    "dbfs:/Volumes/"
    "payrecon_enterprise_payment_reconciliation_and_revenue_leakage_platform/"
    "payrecon_project/"
    "order_system"
)

EXPECTED_FILES = [
    "olist_orders_dataset.csv",
    "olist_order_payments_dataset.csv",
    "olist_order_items_dataset.csv",
    "olist_customers_dataset.csv",
    "olist_products_dataset.csv",
    "olist_sellers_dataset.csv",
    "olist_order_reviews_dataset.csv",
    "olist_geolocation_dataset.csv",
    "product_category_name_translation.csv",
    "bank_settlements.csv",
    "gateway_transactions.csv"
]


# --------------------------------------------------
# 2. LOGGING
# --------------------------------------------------

LOG_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler(
            LOG_DIR / "databricks_upload.log",
            encoding="utf-8"
        ),
        logging.StreamHandler()
    ],
)
logger = logging.getLogger("payrecon.upload")


# --------------------------------------------------
# 3. EXECUTE DATABRICKS CLI COMMAND
# --------------------------------------------------

def run_cli(command):

    DATABRICKS_CLI = r"C:\Users\ABHINAY\AppData\Local\Microsoft\WinGet\Links\databricks.exe"
    if not DATABRICKS_CLI:
        raise RuntimeError(
            "Databricks CLI not found in PATH. Restart your terminal."
        )

    full_command = [DATABRICKS_CLI] + command[1:] + [
        "--profile",
        DATABRICKS_PROFILE
    ]

    logger.info("Executing: %s", " ".join(full_command))

    try:
        result = subprocess.run(
            full_command,
            capture_output=True,
            text=True,
            check=True,
            timeout=1800
        )

        if result.stdout.strip():
            logger.info(result.stdout.strip())

        return result.stdout

    except subprocess.TimeoutExpired as error:
        logger.error("Databricks CLI command timed out.")
        raise RuntimeError("Upload command timed out.") from error

    except subprocess.CalledProcessError as error:
        logger.error("Databricks CLI command failed.")
        logger.error("Error: %s", error.stderr)
        raise RuntimeError(
            "Databricks operation failed."
        ) from error

    except OSError as error:
        logger.error("Unable to execute Databricks CLI: %s", error)
        raise RuntimeError(
            "Databricks CLI is unavailable."
        ) from error


# --------------------------------------------------
# 4. VALIDATE BATCH BEFORE UPLOAD
# --------------------------------------------------

def validate_batch(batch_id):
    report_path = REPORT_DIR / f"{batch_id}_report.json"
    source_dir = VALIDATED_DIR / batch_id

    if not report_path.exists():
        raise FileNotFoundError(
            f"Validation report not found: {report_path}"
        )

    with report_path.open("r", encoding="utf-8") as file:
        report = json.load(file)

    if report.get("batch_status") != "SUCCESS":
        raise ValueError(
            "Batch did not pass file validation."
        )

    if report.get("batch_id") != batch_id:
        raise ValueError(
            "Batch ID in validation report does not match."
        )

    if not source_dir.exists():
        raise FileNotFoundError(
            f"Validated directory not found: {source_dir}"
        )

    missing_files = [
        file_name
        for file_name in EXPECTED_FILES
        if not (source_dir / file_name).is_file()
    ]
    if missing_files:
        raise ValueError(
            f"Validated batch is missing files: {missing_files}"
        )

    logger.info(
        "Batch validation confirmed: %s",
        batch_id
    )
    return source_dir


# --------------------------------------------------
# 5. UPLOAD TO UNITY CATALOG VOLUME
# --------------------------------------------------

def upload_batch(batch_id, source_dir):
    destination = f"{VOLUME_PATH}/{batch_id}"
    logger.info("Creating destination: %s", destination)

    #run_cli([
    #    "databricks",
    #    "fs",
    #    "mkdir",
    #    f"{VOLUME_PATH}"
    #])
    run_cli([
        "databricks",
        "fs",
        "mkdir",
        destination
    ])

    logger.info("Starting file upload.")
    run_cli([
        "databricks",
        "fs",
        "cp",
        str(source_dir),
        destination,
        "--recursive",
        "--overwrite"
    ])
    logger.info("Upload command completed.")


# --------------------------------------------------
# 6. VERIFY REMOTE FILES
# --------------------------------------------------

def verify_upload(batch_id):
    destination = f"{VOLUME_PATH}/{batch_id}/"
    output = run_cli([
        "databricks",
        "fs",
        "ls",
        destination
    ])

    remote_files = {
        line.strip().split()[-1]
        for line in output.splitlines()
        if line.strip()
    }

    missing_files = [
        file_name
        for file_name in EXPECTED_FILES
        if file_name not in remote_files
    ]

    if missing_files:
        raise RuntimeError(
            f"Remote verification failed. Missing: {missing_files}"
        )

    logger.info(
        "All %s files verified in Databricks.",
        len(EXPECTED_FILES)
    )


# --------------------------------------------------
# 7. MAIN
# --------------------------------------------------

def main():

    parser = argparse.ArgumentParser(
        description="Upload validated PayRecon files to Databricks."
    )

    parser.add_argument(
        "--batch-id",
        required=True,
        help="Validated batch ID to upload."
    )
    args = parser.parse_args()
    batch_id = args.batch_id

    try:
        logger.info("Starting Databricks upload.")
        logger.info("Batch ID: %s", batch_id)
        source_dir = validate_batch(batch_id)
        upload_batch(batch_id, source_dir)
        verify_upload(batch_id)

        logger.info(
            "UPLOAD SUCCESSFUL | Batch ID: %s",
            batch_id
        )

    except Exception:
        logger.exception(
            "UPLOAD FAILED | Batch ID: %s",
            batch_id
        )
        raise SystemExit(1)


if __name__ == "__main__":
    main()
