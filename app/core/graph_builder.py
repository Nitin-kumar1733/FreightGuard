import networkx as nx
from typing import Dict, List, Any, Optional
from sqlalchemy.orm import Session
from app.models.carrier import Carrier
from app.models.contract import CarrierContract, ContractRateCard
from app.models.shipment import Shipment
from app.models.bol import BillOfLading
from app.models.freight_bill import FreightBill
from app.models.audit import GraphEdge
from app.core.logging import get_logger

logger = get_logger(__name__)


class FreightGraph:
    def __init__(self):
        self.graph = nx.DiGraph()
    
    def add_carrier(self, carrier: Carrier):
        self.graph.add_node(
            f"carrier:{carrier.id}",
            type="carrier",
            id=carrier.id,
            name=carrier.name,
            code=carrier.carrier_code,
            status=carrier.status
        )
    
    def add_contract(self, contract: CarrierContract):
        contract_node = f"contract:{contract.id}"
        carrier_node = f"carrier:{contract.carrier_id}"
        
        self.graph.add_node(
            contract_node,
            type="contract",
            id=contract.id,
            carrier_id=contract.carrier_id,
            effective_date=contract.effective_date.isoformat(),
            expiry_date=contract.expiry_date.isoformat(),
            status=contract.status
        )
        
        self.graph.add_edge(carrier_node, contract_node, edge_type="has_contract")
    
    def add_rate_card(self, rate_card: ContractRateCard):
        rate_node = f"rate_card:{rate_card.id}"
        contract_node = f"contract:{rate_card.contract_id}"
        
        self.graph.add_node(
            rate_node,
            type="rate_card",
            id=str(rate_card.id),
            contract_id=rate_card.contract_id,
            lane=rate_card.lane,
            rate_per_kg=float(rate_card.rate_per_kg) if rate_card.rate_per_kg else None,
            min_charge=float(rate_card.min_charge)
        )
        
        self.graph.add_edge(contract_node, rate_node, edge_type="has_rate_card")
    
    def add_shipment(self, shipment: Shipment):
        shipment_node = f"shipment:{shipment.id}"
        carrier_node = f"carrier:{shipment.carrier_id}"
        contract_node = f"contract:{shipment.contract_id}"
        
        self.graph.add_node(
            shipment_node,
            type="shipment",
            id=shipment.id,
            carrier_id=shipment.carrier_id,
            contract_id=shipment.contract_id,
            lane=shipment.lane,
            shipment_date=shipment.shipment_date.isoformat(),
            total_weight_kg=float(shipment.total_weight_kg),
            status=shipment.status
        )
        
        self.graph.add_edge(carrier_node, shipment_node, edge_type="shipped_by")
        self.graph.add_edge(shipment_node, contract_node, edge_type="uses_contract")
    
    def add_bol(self, bol: BillOfLading):
        bol_node = f"bol:{bol.id}"
        shipment_node = f"shipment:{bol.shipment_id}"
        
        self.graph.add_node(
            bol_node,
            type="bol",
            id=bol.id,
            shipment_id=bol.shipment_id,
            delivery_date=bol.delivery_date.isoformat(),
            actual_weight_kg=float(bol.actual_weight_kg)
        )
        
        self.graph.add_edge(shipment_node, bol_node, edge_type="delivered_by")
    
    def add_freight_bill(self, freight_bill: FreightBill):
        bill_node = f"freight_bill:{freight_bill.id}"
        
        self.graph.add_node(
            bill_node,
            type="freight_bill",
            id=str(freight_bill.id),
            bill_number=freight_bill.bill_number,
            lane=freight_bill.lane,
            billed_weight_kg=float(freight_bill.billed_weight_kg),
            total_amount=float(freight_bill.total_amount),
            status=freight_bill.current_status
        )
        
        if freight_bill.carrier_id:
            carrier_node = f"carrier:{freight_bill.carrier_id}"
            self.graph.add_edge(bill_node, carrier_node, edge_type="billed_by")
        
        if freight_bill.shipment_reference:
            shipment_node = f"shipment:{freight_bill.shipment_reference}"
            if self.graph.has_node(shipment_node):
                self.graph.add_edge(bill_node, shipment_node, edge_type="references_shipment")
    
    def find_contracts_for_carrier_lane(self, carrier_id: str, lane: str) -> List[str]:
        carrier_node = f"carrier:{carrier_id}"
        
        if not self.graph.has_node(carrier_node):
            return []
        
        contracts = []
        for neighbor in self.graph.neighbors(carrier_node):
            if self.graph.nodes[neighbor].get("type") == "contract":
                for rate_neighbor in self.graph.neighbors(neighbor):
                    if self.graph.nodes[rate_neighbor].get("type") == "rate_card":
                        if self.graph.nodes[rate_neighbor].get("lane") == lane:
                            contracts.append(self.graph.nodes[neighbor].get("id"))
                            break
        
        return contracts
    
    def find_shipments_for_carrier_lane(self, carrier_id: str, lane: str) -> List[str]:
        carrier_node = f"carrier:{carrier_id}"
        
        if not self.graph.has_node(carrier_node):
            return []
        
        shipments = []
        for neighbor in self.graph.neighbors(carrier_node):
            if self.graph.nodes[neighbor].get("type") == "shipment":
                if self.graph.nodes[neighbor].get("lane") == lane:
                    shipments.append(self.graph.nodes[neighbor].get("id"))
        
        return shipments
    
    def get_shipment_details(self, shipment_id: str) -> Optional[Dict[str, Any]]:
        shipment_node = f"shipment:{shipment_id}"
        
        if not self.graph.has_node(shipment_node):
            return None
        
        return dict(self.graph.nodes[shipment_node])
    
    def get_bols_for_shipment(self, shipment_id: str) -> List[Dict[str, Any]]:
        shipment_node = f"shipment:{shipment_id}"
        
        if not self.graph.has_node(shipment_node):
            return []
        
        bols = []
        for neighbor in self.graph.neighbors(shipment_node):
            if self.graph.nodes[neighbor].get("type") == "bol":
                bols.append(dict(self.graph.nodes[neighbor]))
        
        return bols


class GraphBuilder:
    @staticmethod
    def build_from_database(db: Session) -> FreightGraph:
        graph = FreightGraph()
        
        carriers = db.query(Carrier).all()
        for carrier in carriers:
            graph.add_carrier(carrier)
        
        contracts = db.query(CarrierContract).all()
        for contract in contracts:
            graph.add_contract(contract)
        
        rate_cards = db.query(ContractRateCard).all()
        for rate_card in rate_cards:
            graph.add_rate_card(rate_card)
        
        shipments = db.query(Shipment).all()
        for shipment in shipments:
            graph.add_shipment(shipment)
        
        bols = db.query(BillOfLading).all()
        for bol in bols:
            graph.add_bol(bol)
        
        freight_bills = db.query(FreightBill).all()
        for bill in freight_bills:
            graph.add_freight_bill(bill)
        
        logger.info(f"Built graph with {graph.graph.number_of_nodes()} nodes and {graph.graph.number_of_edges()} edges")
        
        return graph
    
    @staticmethod
    def persist_edges_to_database(db: Session, graph: FreightGraph):
        db.query(GraphEdge).delete()
        
        for source, target, data in graph.graph.edges(data=True):
            source_type, source_id = source.split(":", 1)
            target_type, target_id = target.split(":", 1)
            
            edge = GraphEdge(
                source_entity_type=source_type,
                source_entity_id=source_id,
                edge_type=data.get("edge_type", "unknown"),
                target_entity_type=target_type,
                target_entity_id=target_id,
                properties={}
            )
            db.add(edge)
        
        db.commit()
        logger.info(f"Persisted {graph.graph.number_of_edges()} edges to database")
