
import csv
import json
import logging
import shutil
from datetime import datetime
from pathlib import Path


# --------------------------------------------------
# 1. PROJECT PATHS
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[3]

INCOMING_DIR = PROJECT_ROOT / "PayRecon" / "data"
VALIDATED_DIR = PROJECT_ROOT / "PayRecon" / "data" / "validated"
REJECTED_DIR = PROJECT_ROOT / "PayRecon" / "data" / "rejected"
LOG_DIR = PROJECT_ROOT / "PayRecon" / "logs" / "ingestion"

BATCH_ID = datetime.now().strftime("BATCH_%Y%m%d_%H%M%S")


# --------------------------------------------------
# 2. EXPECTED SOURCE FILES AND SCHEMAS
# --------------------------------------------------

EXPECTED_SCHEMAS = {
    "olist_orders_dataset.csv": [
        "order_id",
        "customer_id",
        "order_status",
        "order_purchase_timestamp",
        "order_approved_at",
        "order_delivered_carrier_date",
        "order_delivered_customer_date",
        "order_estimated_delivery_date",
    ],

    "olist_order_payments_dataset.csv": [
        "order_id",
        "payment_sequential",
        "payment_type",
        "payment_installments",
        "payment_value",
    ],

    "olist_order_items_dataset.csv": [
        "order_id",
        "order_item_id",
        "product_id",
        "seller_id",
        "shipping_limit_date",
        "price",
        "freight_value",
    ],

    "olist_customers_dataset.csv": [
        "customer_id",
        "customer_unique_id",
        "customer_zip_code_prefix",
        "customer_city",
        "customer_state",
    ],

    "olist_products_dataset.csv": [
        "product_id",
        "product_category_name",
        "product_name_lenght",
        "product_description_lenght",
        "product_photos_qty",
        "product_weight_g",
        "product_length_cm",
        "product_height_cm",
        "product_width_cm",
    ],

    "olist_sellers_dataset.csv": [
        "seller_id",
        "seller_zip_code_prefix",
        "seller_city",
        "seller_state",
    ],

    "olist_order_reviews_dataset.csv": [
        "review_id",
        "order_id",
        "review_score",
        "review_comment_title",
        "review_comment_message",
        "review_creation_date",
        "review_answer_timestamp",
    ],

    "olist_geolocation_dataset.csv": [
        "geolocation_zip_code_prefix",
        "geolocation_lat",
        "geolocation_lng",
        "geolocation_city",
        "geolocation_state",
    ],

    "product_category_name_translation.csv": [
        "product_category_name",
        "product_category_name_english",
    ],

    "bank_settlements.csv": [
        "settlement_id",
        "gateway_transaction_id",
        "source_payment_key",
        "order_id",
        "payment_sequential",
        "gross_amount",
        "gateway_fee",
        "bank_fee",
        "settled_amount",
        "expected_settlement_date",
        "settlement_date",
        "settlement_status",
        "currency",
        "is_synthetic"
    ],

    "gateway_transactions.csv": [
        "gateway_transaction_id",
        "order_id",
        "payment_sequential",
        "source_payment_key",
        "payment_type",
        "transaction_amount",
        "transaction_status",
        "transaction_date",
        "gateway_fee",
        "currency"
    ],
}


# --------------------------------------------------
# 3. LOGGING CONFIGURATION
# --------------------------------------------------

LOG_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    handlers=[
        logging.FileHandler(
            LOG_DIR / f"{BATCH_ID}.log",
            encoding="utf-8"
        ),
        logging.StreamHandler()
    ],
)

logger = logging.getLogger("payrecon.ingestion")


# --------------------------------------------------
# 4. VALIDATE INDIVIDUAL CSV FILE
# --------------------------------------------------

def validate_csv(file_path, expected_columns):
    result = {
        "file_name": file_path.name,
        "status": "FAILED",
        "row_count": 0,
        "missing_columns": [],
        "unexpected_columns": [],
        "errors": [],
        "warnings": [],
    }

    if not file_path.exists():
        result["errors"].append("File does not exist.")
        return result

    if file_path.stat().st_size == 0:
        result["errors"].append("File is empty (zero bytes).")
        return result

    try:
        with file_path.open(
            mode="r",
            encoding="utf-8-sig",
            newline=""
        ) as csv_file:
            reader = csv.reader(csv_file, strict=True)
            header = next(reader, None)
            if not header:
                result["errors"].append("CSV header is missing.")
                return result

            # Remove accidental spaces around column names
            header = [column.strip() for column in header]
            if any(not column for column in header):
                result["errors"].append(
                    "One or more column names are empty."
                )

            if len(header) != len(set(header)):
                result["errors"].append(
                    "Duplicate column names detected."
                )

            expected_set = set(expected_columns)
            actual_set = set(header)

            missing = sorted(expected_set - actual_set)
            unexpected = sorted(actual_set - expected_set)

            result["missing_columns"] = missing
            result["unexpected_columns"] = unexpected

            if missing:
                result["errors"].append(
                    f"Missing required columns: {missing}"
                )

            if unexpected:
                result["warnings"].append(
                    f"Unexpected columns found: {unexpected}"
                )

            # Validate record structure and count rows
            expected_width = len(header)

            for row_number, row in enumerate(reader, start=2):
                # Ignore completely blank lines
                if not row or all(not value.strip() for value in row):
                    continue

                if len(row) != expected_width:
                    result["errors"].append(
                        f"Malformed row at line {row_number}: "
                        f"expected {expected_width} columns, "
                        f"found {len(row)}."
                    )
                    # Stop after the first malformed row
                    break

                result["row_count"] += 1

            if result["row_count"] == 0:
                result["errors"].append(
                    "CSV contains no data records."
                )

    except UnicodeDecodeError as error:
        result["errors"].append(
            f"File encoding error: {error}"
        )

    except csv.Error as error:
        result["errors"].append(
            f"CSV parsing error: {error}"
        )

    except OSError as error:
        result["errors"].append(
            f"File access error: {error}"
        )

    if not result["errors"]:
        result["status"] = "SUCCESS"

    return result


# --------------------------------------------------
# 5. VALIDATE ALL MANDATORY FILES
# --------------------------------------------------

def validate_batch():

    logger.info("Starting PayRecon file validation.")
    logger.info("Batch ID: %s", BATCH_ID)
    results = []
    print(f"{PROJECT_ROOT}")
    if not INCOMING_DIR.exists():
        logger.error(
            "Incoming directory does not exist: %s",
            INCOMING_DIR
        )
        return results, False

    for file_name, expected_columns in EXPECTED_SCHEMAS.items():
        file_path = INCOMING_DIR / file_name
        logger.info("Validating file: %s", file_name)
        result = validate_csv(file_path, expected_columns)
        results.append(result)
        if result["status"] == "SUCCESS":
            logger.info(
                "SUCCESS | %s | Rows: %s",
                file_name,
                result["row_count"]
            )
        else:
            logger.error(
                "FAILED | %s | Errors: %s",
                file_name,
                result["errors"]
            )
    batch_success = (
        len(results) == len(EXPECTED_SCHEMAS)
        and all(r["status"] == "SUCCESS" for r in results)
    )

    return results, batch_success


# --------------------------------------------------
# 6. COPY FILES BASED ON VALIDATION RESULT
# --------------------------------------------------

def handle_files(results, batch_success):

    if batch_success:
        destination = VALIDATED_DIR / BATCH_ID 
        destination.mkdir(parents=True, exist_ok=True)
        for result in results:
            source = INCOMING_DIR / result["file_name"]
            shutil.copy2(source, destination / source.name)

        logger.info(
            "All files passed validation. Batch copied to: %s",
            destination
        )
    else:
        destination = REJECTED_DIR / BATCH_ID
        destination.mkdir(parents=True, exist_ok=True)
        for result in results:
            if result["status"] == "FAILED":
                source = INCOMING_DIR / result["file_name"]
                if source.exists():
                    shutil.copy2(
                        source,
                        destination / source.name
                    )

        logger.error(
            "Batch rejected. Failed files copied to: %s",
            destination
        )


# --------------------------------------------------
# 7. GENERATE VALIDATION REPORT
# --------------------------------------------------

def generate_report(results, batch_success):

    report = {
        "batch_id": BATCH_ID,
        "validation_timestamp": datetime.now().isoformat(),
        "batch_status": (
            "SUCCESS" if batch_success else "FAILED"
        ),
        "total_mandatory_files": len(EXPECTED_SCHEMAS),
        "files_passed": sum(
            r["status"] == "SUCCESS" for r in results
        ),
        "files_failed": sum(
            r["status"] == "FAILED" for r in results
        ),
        "files": results,
    }

    report_dir = LOG_DIR / "reports"
    report_dir.mkdir(parents=True, exist_ok=True)
    report_path = report_dir / f"{BATCH_ID}_report.json"
    with report_path.open("w", encoding="utf-8") as report_file:
        json.dump(report, report_file, indent=4)
    logger.info("Validation report saved: %s", report_path)
    return report


# --------------------------------------------------
# 8. MAIN EXECUTION
# --------------------------------------------------

def main():
    results, batch_success = validate_batch()
    handle_files(results, batch_success)
    report = generate_report(results, batch_success)
    logger.info("-----------------------------------")
    logger.info("BATCH STATUS: %s", report["batch_status"])
    logger.info("FILES PASSED: %s", report["files_passed"])
    logger.info("FILES FAILED: %s", report["files_failed"])
    logger.info("-----------------------------------")
    if not batch_success:
        raise SystemExit(1)

if __name__ == "__main__":
    main()
