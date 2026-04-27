#!/usr/bin/env python3
"""
Build or update the graph representation from relational data.

This script reads entities from the database and creates/updates
the graph_edges table for graph-based queries.
"""

import sys
from pathlib import Path
from typing import List, Tuple

sys.path.append(str(Path(__file__).resolve().parents[1]))

from sqlalchemy.orm import Session
from app.db.session import SessionLocal
from app.models.carrier import Carrier
from app.models.contract import CarrierContract, ContractRateCard
from app.models.shipment import Shipment
from app.models.bol import BillOfLading
from app.models.freight_bill import FreightBill
from app.models.audit import GraphEdge
from app.core.logging import get_logger

logger = get_logger(__name__)


def clear_graph_edges(db: Session) -> int:
    """Clear all existing graph edges."""
    count = db.query(GraphEdge).count()
    db.query(GraphEdge).delete()
    db.commit()
    logger.info(f"Cleared {count} existing graph edges")
    return count


def build_carrier_edges(db: Session) -> List[GraphEdge]:
    """Build edges from carriers to contracts."""
    edges = []
    contracts = db.query(CarrierContract).all()
    
    for contract in contracts:
        edge = GraphEdge(
            source_entity_type="carrier",
            source_entity_id=contract.carrier_id,
            edge_type="has_contract",
            target_entity_type="contract",
            target_entity_id=contract.id,
            properties={
                "effective_date": contract.effective_date.isoformat(),
                "expiry_date": contract.expiry_date.isoformat(),
                "status": contract.status.value
            }
        )
        edges.append(edge)
    
    logger.info(f"Built {len(edges)} carrier → contract edges")
    return edges


def build_contract_edges(db: Session) -> List[GraphEdge]:
    """Build edges from contracts to rate cards."""
    edges = []
    rate_cards = db.query(ContractRateCard).all()
    
    for rate_card in rate_cards:
        edge = GraphEdge(
            source_entity_type="contract",
            source_entity_id=rate_card.contract_id,
            edge_type="has_rate_card",
            target_entity_type="rate_card",
            target_entity_id=str(rate_card.id),
            properties={
                "lane": rate_card.lane,
                "rate_per_kg": float(rate_card.rate_per_kg) if rate_card.rate_per_kg else None,
                "min_charge": float(rate_card.min_charge)
            }
        )
        edges.append(edge)
    
    logger.info(f"Built {len(edges)} contract → rate_card edges")
    return edges


def build_shipment_edges(db: Session) -> List[GraphEdge]:
    """Build edges for shipments."""
    edges = []
    shipments = db.query(Shipment).all()
    
    for shipment in shipments:
        # Carrier → Shipment
        edge1 = GraphEdge(
            source_entity_type="carrier",
            source_entity_id=shipment.carrier_id,
            edge_type="shipped_by",
            target_entity_type="shipment",
            target_entity_id=shipment.id,
            properties={
                "lane": shipment.lane,
                "shipment_date": shipment.shipment_date.isoformat(),
                "status": shipment.status.value
            }
        )
        edges.append(edge1)
        
        # Shipment → Contract
        if shipment.contract_id:
            edge2 = GraphEdge(
                source_entity_type="shipment",
                source_entity_id=shipment.id,
                edge_type="uses_contract",
                target_entity_type="contract",
                target_entity_id=shipment.contract_id,
                properties={}
            )
            edges.append(edge2)
    
    logger.info(f"Built {len(edges)} shipment-related edges")
    return edges


def build_bol_edges(db: Session) -> List[GraphEdge]:
    """Build edges from shipments to BOLs."""
    edges = []
    bols = db.query(BillOfLading).all()
    
    for bol in bols:
        edge = GraphEdge(
            source_entity_type="shipment",
            source_entity_id=bol.shipment_id,
            edge_type="delivered_by",
            target_entity_type="bol",
            target_entity_id=bol.id,
            properties={
                "delivery_date": bol.delivery_date.isoformat(),
                "actual_weight_kg": float(bol.actual_weight_kg)
            }
        )
        edges.append(edge)
    
    logger.info(f"Built {len(edges)} shipment → BOL edges")
    return edges


def build_freight_bill_edges(db: Session) -> List[GraphEdge]:
    """Build edges for freight bills."""
    edges = []
    freight_bills = db.query(FreightBill).all()
    
    for bill in freight_bills:
        # FreightBill → Carrier
        if bill.carrier_id:
            edge1 = GraphEdge(
                source_entity_type="freight_bill",
                source_entity_id=str(bill.id),
                edge_type="billed_by",
                target_entity_type="carrier",
                target_entity_id=bill.carrier_id,
                properties={
                    "bill_number": bill.bill_number,
                    "total_amount": float(bill.total_amount)
                }
            )
            edges.append(edge1)
        
        # FreightBill → Shipment
        if bill.shipment_reference:
            edge2 = GraphEdge(
                source_entity_type="freight_bill",
                source_entity_id=str(bill.id),
                edge_type="references_shipment",
                target_entity_type="shipment",
                target_entity_id=bill.shipment_reference,
                properties={}
            )
            edges.append(edge2)
    
    logger.info(f"Built {len(edges)} freight bill edges")
    return edges


def build_graph(db: Session, clear_existing: bool = True) -> int:
    """
    Build the complete graph representation.
    
    Args:
        db: Database session
        clear_existing: If True, clear existing edges first
    
    Returns:
        Number of edges created
    """
    logger.info("Starting graph build...")
    
    if clear_existing:
        clear_graph_edges(db)
    
    all_edges = []
    
    # Build edges for each entity type
    all_edges.extend(build_carrier_edges(db))
    all_edges.extend(build_contract_edges(db))
    all_edges.extend(build_shipment_edges(db))
    all_edges.extend(build_bol_edges(db))
    all_edges.extend(build_freight_bill_edges(db))
    
    # Bulk insert
    db.bulk_save_objects(all_edges)
    db.commit()
    
    logger.info(f"✅ Graph build complete: {len(all_edges)} edges created")
    return len(all_edges)


def verify_graph(db: Session) -> dict:
    """Verify graph integrity and return statistics."""
    stats = {}
    
    # Count edges by type
    edge_types = db.query(
        GraphEdge.edge_type,
        sa.func.count(GraphEdge.id)
    ).group_by(GraphEdge.edge_type).all()
    
    stats["edge_types"] = {edge_type: count for edge_type, count in edge_types}
    stats["total_edges"] = db.query(GraphEdge).count()
    
    # Count entities
    stats["carriers"] = db.query(Carrier).count()
    stats["contracts"] = db.query(CarrierContract).count()
    stats["rate_cards"] = db.query(ContractRateCard).count()
    stats["shipments"] = db.query(Shipment).count()
    stats["bols"] = db.query(BillOfLading).count()
    stats["freight_bills"] = db.query(FreightBill).count()
    
    return stats


def print_stats(stats: dict):
    """Print graph statistics."""
    print("\n" + "="*60)
    print("GRAPH STATISTICS")
    print("="*60)
    
    print("\nEntities:")
    print(f"  Carriers:      {stats['carriers']:>6}")
    print(f"  Contracts:     {stats['contracts']:>6}")
    print(f"  Rate Cards:    {stats['rate_cards']:>6}")
    print(f"  Shipments:     {stats['shipments']:>6}")
    print(f"  BOLs:          {stats['bols']:>6}")
    print(f"  Freight Bills: {stats['freight_bills']:>6}")
    
    print("\nEdges by Type:")
    for edge_type, count in sorted(stats['edge_types'].items()):
        print(f"  {edge_type:.<30} {count:>6}")
    
    print(f"\nTotal Edges: {stats['total_edges']}")
    print("="*60 + "\n")


if __name__ == "__main__":
    import argparse
    import sqlalchemy as sa
    
    parser = argparse.ArgumentParser(description="Build graph representation from database")
    parser.add_argument("--no-clear", action="store_true", help="Don't clear existing edges")
    parser.add_argument("--verify-only", action="store_true", help="Only verify, don't rebuild")
    parser.add_argument("--stats", action="store_true", help="Show statistics")
    args = parser.parse_args()
    
    db = SessionLocal()
    try:
        if args.verify_only or args.stats:
            stats = verify_graph(db)
            print_stats(stats)
        else:
            edge_count = build_graph(db, clear_existing=not args.no_clear)
            
            if args.stats:
                stats = verify_graph(db)
                print_stats(stats)
            
            logger.info(f"Graph build successful: {edge_count} edges")
    
    except Exception as e:
        logger.error(f"Graph build failed: {e}", exc_info=True)
        sys.exit(1)
    finally:
        db.close()
