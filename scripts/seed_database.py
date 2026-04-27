import json
import sys
from pathlib import Path
from datetime import datetime
from typing import Optional

sys.path.append(str(Path(__file__).resolve().parents[1]))

from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from app.db.session import SessionLocal
from app.models.carrier import Carrier
from app.models.contract import CarrierContract, ContractRateCard
from app.models.shipment import Shipment
from app.models.bol import BillOfLading
from app.models.enums import ContractStatus, ShipmentStatus
from app.core.logging import get_logger

logger = get_logger(__name__)


def load_seed_data() -> Optional[dict]:
    """Load seed data from JSON file."""
    seed_file = Path(__file__).parent.parent / "seed data logistics.json"
    
    if not seed_file.exists():
        logger.warning(f"Seed file not found: {seed_file}")
        return None
    
    try:
        with open(seed_file, "r", encoding="utf-8") as f:
            data = json.load(f)
            logger.info(f"Loaded seed data from {seed_file}")
            return data
    except json.JSONDecodeError as e:
        logger.error(f"Invalid JSON in seed file: {e}")
        return None
    except Exception as e:
        logger.error(f"Error loading seed file: {e}")
        return None


def seed_carriers(db: Session, carriers_data: list) -> int:
    """Seed carrier data."""
    count = 0
    for carrier_data in carriers_data:
        try:
            carrier = Carrier(
                id=carrier_data["id"],
                name=carrier_data["name"],
                carrier_code=carrier_data["carrier_code"],
                gstin=carrier_data.get("gstin"),
                bank_account=carrier_data.get("bank_account"),
                status=carrier_data.get("status", "active"),
                onboarded_on=datetime.strptime(carrier_data["onboarded_on"], "%Y-%m-%d").date(),
                notes=None
            )
            db.add(carrier)
            count += 1
        except KeyError as e:
            logger.error(f"Missing required field in carrier data: {e}")
        except Exception as e:
            logger.error(f"Error seeding carrier {carrier_data.get('id')}: {e}")
    
    return count


def seed_contracts(db: Session, contracts_data: list) -> int:
    """Seed contract and rate card data."""
    contract_count = 0
    rate_card_count = 0
    
    for contract_data in contracts_data:
        try:
            status_str = contract_data.get("status", "active")
            contract_status = ContractStatus[status_str.upper()] if hasattr(ContractStatus, status_str.upper()) else ContractStatus.ACTIVE
            
            contract = CarrierContract(
                id=contract_data["id"],
                carrier_id=contract_data["carrier_id"],
                effective_date=datetime.strptime(contract_data["effective_date"], "%Y-%m-%d").date(),
                expiry_date=datetime.strptime(contract_data["expiry_date"], "%Y-%m-%d").date(),
                status=contract_status,
                notes=contract_data.get("notes")
            )
            db.add(contract)
            contract_count += 1
            
            for rate_data in contract_data.get("rate_card", []):
                try:
                    rate_card = ContractRateCard(
                        contract_id=contract_data["id"],
                        lane=rate_data["lane"],
                        description=rate_data.get("description"),
                        rate_per_kg=rate_data.get("rate_per_kg"),
                        rate_per_unit=rate_data.get("rate_per_unit"),
                        unit=rate_data.get("unit"),
                        unit_capacity_kg=rate_data.get("unit_capacity_kg"),
                        alternate_rate_per_kg=rate_data.get("alternate_rate_per_kg"),
                        min_charge=rate_data["min_charge"],
                        fuel_surcharge_percent=rate_data["fuel_surcharge_percent"],
                        revised_on=datetime.strptime(rate_data["revised_on"], "%Y-%m-%d").date() if rate_data.get("revised_on") else None,
                        revised_fuel_surcharge_percent=rate_data.get("revised_fuel_surcharge_percent")
                    )
                    db.add(rate_card)
                    rate_card_count += 1
                except Exception as e:
                    logger.error(f"Error seeding rate card for contract {contract_data['id']}: {e}")
        
        except KeyError as e:
            logger.error(f"Missing required field in contract data: {e}")
        except Exception as e:
            logger.error(f"Error seeding contract {contract_data.get('id')}: {e}")
    
    logger.info(f"Seeded {rate_card_count} rate cards")
    return contract_count


def seed_shipments(db: Session, shipments_data: list) -> int:
    """Seed shipment data."""
    count = 0
    for shipment_data in shipments_data:
        try:
            status_str = shipment_data.get("status", "delivered")
            shipment_status = ShipmentStatus.DELIVERED
            if status_str == "partially_delivered":
                shipment_status = ShipmentStatus.PARTIALLY_DELIVERED
            elif status_str == "in_transit":
                shipment_status = ShipmentStatus.IN_TRANSIT
            elif status_str == "planned":
                shipment_status = ShipmentStatus.PLANNED
            
            shipment = Shipment(
                id=shipment_data["id"],
                carrier_id=shipment_data["carrier_id"],
                contract_id=shipment_data["contract_id"],
                lane=shipment_data["lane"],
                shipment_date=datetime.strptime(shipment_data["shipment_date"], "%Y-%m-%d").date(),
                status=shipment_status,
                total_weight_kg=shipment_data["total_weight_kg"],
                notes=shipment_data.get("notes")
            )
            db.add(shipment)
            count += 1
        except KeyError as e:
            logger.error(f"Missing required field in shipment data: {e}")
        except Exception as e:
            logger.error(f"Error seeding shipment {shipment_data.get('id')}: {e}")
    
    return count


def seed_bols(db: Session, bols_data: list) -> int:
    """Seed bill of lading data."""
    count = 0
    for bol_data in bols_data:
        try:
            bol = BillOfLading(
                id=bol_data["id"],
                shipment_id=bol_data["shipment_id"],
                delivery_date=datetime.strptime(bol_data["delivery_date"], "%Y-%m-%d").date(),
                actual_weight_kg=bol_data["actual_weight_kg"],
                notes=bol_data.get("notes")
            )
            db.add(bol)
            count += 1
        except KeyError as e:
            logger.error(f"Missing required field in BOL data: {e}")
        except Exception as e:
            logger.error(f"Error seeding BOL {bol_data.get('id')}: {e}")
    
    return count


def seed_database(db: Session, force: bool = False):
    """
    Seed the database with test data.
    
    Args:
        db: Database session
        force: If True, clear existing data before seeding
    """
    logger.info("Starting database seeding...")
    
    data = load_seed_data()
    if not data:
        logger.error("No seed data available")
        return
    
    existing_carriers = db.query(Carrier).count()
    if existing_carriers > 0 and not force:
        logger.info(f"Database already seeded ({existing_carriers} carriers found). Use force=True to re-seed.")
        return
    
    if force:
        logger.warning("Force mode: Clearing existing data...")
        try:
            db.query(BillOfLading).delete()
            db.query(Shipment).delete()
            db.query(ContractRateCard).delete()
            db.query(CarrierContract).delete()
            db.query(Carrier).delete()
            db.commit()
            logger.info("Existing data cleared")
        except Exception as e:
            logger.error(f"Error clearing data: {e}")
            db.rollback()
            return
    
    try:
        carrier_count = seed_carriers(db, data.get("carriers", []))
        logger.info(f"Seeded {carrier_count} carriers")
        
        contract_count = seed_contracts(db, data.get("carrier_contracts", []))
        logger.info(f"Seeded {contract_count} contracts")
        
        shipment_count = seed_shipments(db, data.get("shipments", []))
        logger.info(f"Seeded {shipment_count} shipments")
        
        bol_count = seed_bols(db, data.get("bills_of_lading", []))
        logger.info(f"Seeded {bol_count} BOLs")
        
        db.commit()
        logger.info("✅ Database seeding completed successfully")
        logger.info(f"Summary: {carrier_count} carriers, {contract_count} contracts, {shipment_count} shipments, {bol_count} BOLs")
        
    except IntegrityError as e:
        logger.error(f"Database integrity error during seeding: {e}")
        db.rollback()
        raise
    except Exception as e:
        logger.error(f"Seeding failed: {e}", exc_info=True)
        db.rollback()
        raise


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Seed FreightGuard database")
    parser.add_argument("--force", action="store_true", help="Force re-seed (clears existing data)")
    args = parser.parse_args()
    
    db = SessionLocal()
    try:
        seed_database(db, force=args.force)
    except Exception as e:
        logger.error(f"Seeding script failed: {e}")
        sys.exit(1)
    finally:
        db.close()
