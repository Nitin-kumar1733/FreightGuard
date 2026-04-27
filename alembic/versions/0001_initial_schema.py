"""Initial schema with all tables and indexes

Revision ID: 0001_initial_schema
Revises: 
Create Date: 2025-04-25 18:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '0001_initial_schema'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create enum types
    op.execute("""
        CREATE TYPE freightbillstatus AS ENUM (
            'ingested', 'matching', 'awaiting_review', 'approved', 
            'disputed', 'flagged', 'completed', 'rejected'
        )
    """)
    
    op.execute("""
        CREATE TYPE reviewaction AS ENUM (
            'approve', 'dispute', 'modify', 'request_info'
        )
    """)
    
    op.execute("""
        CREATE TYPE carriermatchmethod AS ENUM (
            'exact', 'fuzzy_llm', 'manual', 'unknown'
        )
    """)
    
    op.execute("""
        CREATE TYPE validationstatus AS ENUM (
            'pass', 'fail', 'warning', 'not_applicable'
        )
    """)
    
    op.execute("""
        CREATE TYPE contractstatus AS ENUM (
            'active', 'expired', 'superseded', 'draft'
        )
    """)
    
    op.execute("""
        CREATE TYPE shipmentstatus AS ENUM (
            'planned', 'in_transit', 'delivered', 'partially_delivered', 'cancelled'
        )
    """)
    
    op.execute("""
        CREATE TYPE reviewpriority AS ENUM (
            'high', 'medium', 'low'
        )
    """)
    
    op.execute("""
        CREATE TYPE auditeventtype AS ENUM (
            'freight_bill.submitted', 'carrier.matched', 'contract.matched',
            'shipment.matched', 'validation.completed', 'confidence.scored',
            'decision.auto_approved', 'decision.auto_rejected', 'review.queued',
            'review.assigned', 'review.completed', 'freight_bill.approved',
            'freight_bill.rejected', 'freight_bill.disputed', 'freight_bill.modified',
            'duplicate.detected', 'workflow.interrupted', 'workflow.resumed'
        )
    """)
    
    # Carriers table
    op.create_table(
        'carriers',
        sa.Column('id', sa.String(50), primary_key=True),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('carrier_code', sa.String(10), nullable=False, unique=True),
        sa.Column('gstin', sa.String(20), nullable=True),
        sa.Column('bank_account', sa.String(100), nullable=True),
        sa.Column('status', sa.String(20), nullable=False, server_default='active'),
        sa.Column('onboarded_on', sa.Date, nullable=False),
        sa.Column('notes', sa.Text, nullable=True),
        sa.Column('created_at', sa.DateTime, nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('updated_at', sa.DateTime, nullable=False, server_default=sa.text('CURRENT_TIMESTAMP'))
    )
    op.create_index('idx_carrier_name', 'carriers', ['name'])
    op.create_index('idx_carrier_code', 'carriers', ['carrier_code'])
    
    # Carrier Contracts table
    op.create_table(
        'carrier_contracts',
        sa.Column('id', sa.String(50), primary_key=True),
        sa.Column('carrier_id', sa.String(50), sa.ForeignKey('carriers.id', ondelete='CASCADE'), nullable=False),
        sa.Column('effective_date', sa.Date, nullable=False),
        sa.Column('expiry_date', sa.Date, nullable=False),
        sa.Column('status', postgresql.ENUM(name='contractstatus', create_type=False), nullable=False, server_default='active'),
        sa.Column('notes', sa.Text, nullable=True),
        sa.Column('created_at', sa.DateTime, nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('updated_at', sa.DateTime, nullable=False, server_default=sa.text('CURRENT_TIMESTAMP'))
    )
    op.create_index('idx_contract_carrier_dates', 'carrier_contracts', ['carrier_id', 'effective_date', 'expiry_date'])
    op.create_index('idx_contract_status', 'carrier_contracts', ['status'])
    
    # Contract Rate Cards table
    op.create_table(
        'contract_rate_cards',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('contract_id', sa.String(50), sa.ForeignKey('carrier_contracts.id', ondelete='CASCADE'), nullable=False),
        sa.Column('lane', sa.String(50), nullable=False),
        sa.Column('description', sa.Text, nullable=True),
        sa.Column('rate_per_kg', sa.Numeric(10, 2), nullable=True),
        sa.Column('rate_per_unit', sa.Numeric(10, 2), nullable=True),
        sa.Column('unit', sa.String(10), nullable=True),
        sa.Column('unit_capacity_kg', sa.Numeric(10, 2), nullable=True),
        sa.Column('alternate_rate_per_kg', sa.Numeric(10, 2), nullable=True),
        sa.Column('min_charge', sa.Numeric(10, 2), nullable=False),
        sa.Column('fuel_surcharge_percent', sa.Numeric(5, 2), nullable=False),
        sa.Column('revised_on', sa.Date, nullable=True),
        sa.Column('revised_fuel_surcharge_percent', sa.Numeric(5, 2), nullable=True),
        sa.Column('created_at', sa.DateTime, nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('updated_at', sa.DateTime, nullable=False, server_default=sa.text('CURRENT_TIMESTAMP'))
    )
    op.create_index('idx_rate_card_contract_lane', 'contract_rate_cards', ['contract_id', 'lane'])
    
    # Shipments table
    op.create_table(
        'shipments',
        sa.Column('id', sa.String(50), primary_key=True),
        sa.Column('carrier_id', sa.String(50), sa.ForeignKey('carriers.id', ondelete='CASCADE'), nullable=False),
        sa.Column('contract_id', sa.String(50), sa.ForeignKey('carrier_contracts.id', ondelete='SET NULL'), nullable=True),
        sa.Column('lane', sa.String(50), nullable=False),
        sa.Column('shipment_date', sa.Date, nullable=False),
        sa.Column('status', postgresql.ENUM(name='shipmentstatus', create_type=False), nullable=False, server_default='planned'),
        sa.Column('total_weight_kg', sa.Numeric(10, 2), nullable=False),
        sa.Column('notes', sa.Text, nullable=True),
        sa.Column('created_at', sa.DateTime, nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('updated_at', sa.DateTime, nullable=False, server_default=sa.text('CURRENT_TIMESTAMP'))
    )
    op.create_index('idx_shipment_carrier_lane', 'shipments', ['carrier_id', 'lane'])
    op.create_index('idx_shipment_date', 'shipments', ['shipment_date'])
    
    # Bills of Lading table
    op.create_table(
        'bills_of_lading',
        sa.Column('id', sa.String(50), primary_key=True),
        sa.Column('shipment_id', sa.String(50), sa.ForeignKey('shipments.id', ondelete='CASCADE'), nullable=False),
        sa.Column('delivery_date', sa.Date, nullable=False),
        sa.Column('actual_weight_kg', sa.Numeric(10, 2), nullable=False),
        sa.Column('notes', sa.Text, nullable=True),
        sa.Column('created_at', sa.DateTime, nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('updated_at', sa.DateTime, nullable=False, server_default=sa.text('CURRENT_TIMESTAMP'))
    )
    op.create_index('idx_bol_shipment', 'bills_of_lading', ['shipment_id'])
    op.create_index('idx_bol_delivery_date', 'bills_of_lading', ['delivery_date'])
    
    # Freight Bills table
    op.create_table(
        'freight_bills',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('carrier_id', sa.String(50), sa.ForeignKey('carriers.id', ondelete='SET NULL'), nullable=True),
        sa.Column('carrier_name_raw', sa.String(255), nullable=False),
        sa.Column('bill_number', sa.String(100), nullable=False),
        sa.Column('bill_date', sa.Date, nullable=False),
        sa.Column('shipment_reference', sa.String(50), sa.ForeignKey('shipments.id', ondelete='SET NULL'), nullable=True),
        sa.Column('lane', sa.String(50), nullable=False),
        sa.Column('billed_weight_kg', sa.Numeric(10, 2), nullable=False),
        sa.Column('rate_per_kg', sa.Numeric(10, 2), nullable=False),
        sa.Column('billing_unit', sa.String(10), nullable=False, server_default='kg'),
        sa.Column('base_charge', sa.Numeric(12, 2), nullable=False),
        sa.Column('fuel_surcharge', sa.Numeric(12, 2), nullable=False),
        sa.Column('gst_amount', sa.Numeric(12, 2), nullable=False),
        sa.Column('total_amount', sa.Numeric(12, 2), nullable=False),
        sa.Column('submitted_at', sa.DateTime, nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('current_status', postgresql.ENUM(name='freightbillstatus', create_type=False), nullable=False, server_default='ingested'),
        sa.Column('is_duplicate_attempt', sa.Boolean, nullable=False, server_default='false'),
        sa.Column('raw_payload', postgresql.JSONB, nullable=True),
        sa.Column('created_at', sa.DateTime, nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('updated_at', sa.DateTime, nullable=False, server_default=sa.text('CURRENT_TIMESTAMP'))
    )
    op.create_index('idx_freight_bill_carrier_number', 'freight_bills', ['carrier_id', 'bill_number'])
    op.create_index('idx_freight_bill_status', 'freight_bills', ['current_status'])
    op.create_index('idx_freight_bill_submitted', 'freight_bills', ['submitted_at'])
    op.create_index('idx_freight_bill_shipment', 'freight_bills', ['shipment_reference'])
    
    # Freight Bill Validations table
    op.create_table(
        'freight_bill_validations',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('freight_bill_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('freight_bills.id', ondelete='CASCADE'), nullable=False, unique=True),
        sa.Column('matched_carrier_id', sa.String(50), sa.ForeignKey('carriers.id', ondelete='SET NULL'), nullable=True),
        sa.Column('carrier_match_confidence', sa.Numeric(5, 4), nullable=True),
        sa.Column('carrier_match_method', postgresql.ENUM(name='carriermatchmethod', create_type=False), nullable=True),
        sa.Column('carrier_match_evidence', postgresql.JSONB, nullable=True),
        sa.Column('matched_contract_id', sa.String(50), sa.ForeignKey('carrier_contracts.id', ondelete='SET NULL'), nullable=True),
        sa.Column('contract_match_confidence', sa.Numeric(5, 4), nullable=True),
        sa.Column('contract_candidates', postgresql.JSONB, nullable=True),
        sa.Column('contract_match_evidence', postgresql.JSONB, nullable=True),
        sa.Column('matched_shipment_id', sa.String(50), sa.ForeignKey('shipments.id', ondelete='SET NULL'), nullable=True),
        sa.Column('shipment_match_confidence', sa.Numeric(5, 4), nullable=True),
        sa.Column('shipment_match_evidence', postgresql.JSONB, nullable=True),
        sa.Column('matched_bol_id', sa.String(50), sa.ForeignKey('bills_of_lading.id', ondelete='SET NULL'), nullable=True),
        sa.Column('weight_validation_status', postgresql.ENUM(name='validationstatus', create_type=False), nullable=True),
        sa.Column('weight_variance_kg', sa.Numeric(10, 2), nullable=True),
        sa.Column('weight_validation_evidence', postgresql.JSONB, nullable=True),
        sa.Column('rate_validation_status', postgresql.ENUM(name='validationstatus', create_type=False), nullable=True),
        sa.Column('rate_variance_percent', sa.Numeric(5, 2), nullable=True),
        sa.Column('rate_validation_evidence', postgresql.JSONB, nullable=True),
        sa.Column('duplicate_detected', sa.Boolean, nullable=False, server_default='false'),
        sa.Column('duplicate_of_bill_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('freight_bills.id', ondelete='SET NULL'), nullable=True),
        sa.Column('duplicate_evidence', postgresql.JSONB, nullable=True),
        sa.Column('prior_billed_weight_kg', sa.Numeric(10, 2), nullable=True),
        sa.Column('total_allowed_weight_kg', sa.Numeric(10, 2), nullable=True),
        sa.Column('validation_errors', postgresql.JSONB, nullable=True),
        sa.Column('validation_warnings', postgresql.JSONB, nullable=True),
        sa.Column('overall_confidence_score', sa.Numeric(5, 4), nullable=True),
        sa.Column('confidence_breakdown', postgresql.JSONB, nullable=True),
        sa.Column('validated_at', sa.DateTime, nullable=False, server_default=sa.text('CURRENT_TIMESTAMP'))
    )
    op.create_index('idx_validation_freight_bill', 'freight_bill_validations', ['freight_bill_id'])
    op.create_index('idx_validation_confidence', 'freight_bill_validations', ['overall_confidence_score'])
    
    # Workflow States table
    op.create_table(
        'workflow_states',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('freight_bill_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('freight_bills.id', ondelete='CASCADE'), nullable=False, unique=True),
        sa.Column('current_node', sa.String(50), nullable=False),
        sa.Column('state_data', postgresql.JSONB, nullable=False),
        sa.Column('interrupted', sa.Boolean, nullable=False, server_default='false'),
        sa.Column('interrupt_reason', sa.Text, nullable=True),
        sa.Column('resumed_at', sa.DateTime, nullable=True),
        sa.Column('completed_at', sa.DateTime, nullable=True),
        sa.Column('created_at', sa.DateTime, nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('updated_at', sa.DateTime, nullable=False, server_default=sa.text('CURRENT_TIMESTAMP'))
    )
    op.create_index('idx_workflow_freight_bill', 'workflow_states', ['freight_bill_id'])
    op.create_index('idx_workflow_interrupted', 'workflow_states', ['interrupted'])
    
    # Review Queue table
    op.create_table(
        'review_queue',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('freight_bill_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('freight_bills.id', ondelete='CASCADE'), nullable=False, unique=True),
        sa.Column('assigned_to', sa.String(100), nullable=True),
        sa.Column('priority', postgresql.ENUM(name='reviewpriority', create_type=False), nullable=False, server_default='medium'),
        sa.Column('review_reason', sa.Text, nullable=False),
        sa.Column('review_context', postgresql.JSONB, nullable=True),
        sa.Column('queued_at', sa.DateTime, nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('reviewed_at', sa.DateTime, nullable=True),
        sa.Column('review_notes', sa.Text, nullable=True)
    )
    op.create_index('idx_review_queue_status', 'review_queue', ['reviewed_at'])
    op.create_index('idx_review_queue_priority', 'review_queue', ['priority', 'queued_at'])
    op.create_index('idx_review_queue_assigned', 'review_queue', ['assigned_to'])
    
    # Human Review Decisions table
    op.create_table(
        'human_review_decisions',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('freight_bill_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('freight_bills.id', ondelete='CASCADE'), nullable=False),
        sa.Column('reviewer_id', sa.String(100), nullable=False),
        sa.Column('reviewer_name', sa.String(255), nullable=True),
        sa.Column('decision', postgresql.ENUM(name='reviewaction', create_type=False), nullable=False),
        sa.Column('override_reason', sa.Text, nullable=True),
        sa.Column('adjusted_amount', sa.Numeric(12, 2), nullable=True),
        sa.Column('modifications', postgresql.JSONB, nullable=True),
        sa.Column('reviewed_at', sa.DateTime, nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('notes', sa.Text, nullable=True)
    )
    op.create_index('idx_review_decision_freight_bill', 'human_review_decisions', ['freight_bill_id'])
    op.create_index('idx_review_decision_reviewer', 'human_review_decisions', ['reviewer_id'])
    op.create_index('idx_review_decision_date', 'human_review_decisions', ['reviewed_at'])
    
    # Audit Logs table
    op.create_table(
        'audit_logs',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('freight_bill_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('freight_bills.id', ondelete='CASCADE'), nullable=True),
        sa.Column('event_type', postgresql.ENUM(name='auditeventtype', create_type=False), nullable=False),
        sa.Column('actor', sa.String(50), nullable=False),
        sa.Column('actor_details', postgresql.JSONB, nullable=True),
        sa.Column('event_data', postgresql.JSONB, nullable=True),
        sa.Column('timestamp', sa.DateTime, nullable=False, server_default=sa.text('CURRENT_TIMESTAMP'), index=True),
        sa.Column('correlation_id', postgresql.UUID(as_uuid=True), nullable=True)
    )
    op.create_index('idx_audit_freight_bill_time', 'audit_logs', ['freight_bill_id', 'timestamp'])
    op.create_index('idx_audit_event_type', 'audit_logs', ['event_type'])
    op.create_index('idx_audit_correlation', 'audit_logs', ['correlation_id'])
    
    # Graph Edges table
    op.create_table(
        'graph_edges',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('source_entity_type', sa.String(30), nullable=False),
        sa.Column('source_entity_id', sa.String(100), nullable=False),
        sa.Column('edge_type', sa.String(50), nullable=False),
        sa.Column('target_entity_type', sa.String(30), nullable=False),
        sa.Column('target_entity_id', sa.String(100), nullable=False),
        sa.Column('properties', postgresql.JSONB, nullable=True),
        sa.Column('created_at', sa.DateTime, nullable=False, server_default=sa.text('CURRENT_TIMESTAMP')),
        sa.Column('updated_at', sa.DateTime, nullable=False, server_default=sa.text('CURRENT_TIMESTAMP'))
    )
    op.create_index('idx_graph_edge_source', 'graph_edges', ['source_entity_type', 'source_entity_id'])
    op.create_index('idx_graph_edge_target', 'graph_edges', ['target_entity_type', 'target_entity_id'])
    op.create_index('idx_graph_edge_type', 'graph_edges', ['edge_type'])


def downgrade() -> None:
    # Drop tables in reverse order
    op.drop_table('graph_edges')
    op.drop_table('audit_logs')
    op.drop_table('human_review_decisions')
    op.drop_table('review_queue')
    op.drop_table('workflow_states')
    op.drop_table('freight_bill_validations')
    op.drop_table('freight_bills')
    op.drop_table('bills_of_lading')
    op.drop_table('shipments')
    op.drop_table('contract_rate_cards')
    op.drop_table('carrier_contracts')
    op.drop_table('carriers')
    
    # Drop enum types
    op.execute('DROP TYPE IF EXISTS auditeventtype')
    op.execute('DROP TYPE IF EXISTS reviewpriority')
    op.execute('DROP TYPE IF EXISTS shipmentstatus')
    op.execute('DROP TYPE IF EXISTS contractstatus')
    op.execute('DROP TYPE IF EXISTS validationstatus')
    op.execute('DROP TYPE IF EXISTS carriermatchmethod')
    op.execute('DROP TYPE IF EXISTS reviewaction')
    op.execute('DROP TYPE IF EXISTS freightbillstatus')
