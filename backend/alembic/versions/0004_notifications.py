"""Durable optional email notifications; additive schema only."""
from alembic import op, context
import sqlalchemy as sa
revision = "0004_notifications"
down_revision = "0003_deployments"
branch_labels = None
depends_on = None


def upgrade():
    if context.is_offline_mode() or not sa.inspect(op.get_bind()).has_table('notification_counters'):
        op.create_table('notification_counters',
        sa.Column('scope', sa.String(length=100), nullable=False),
        sa.Column('count', sa.Integer(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('scope')
        )
    if context.is_offline_mode() or not sa.inspect(op.get_bind()).has_table('notification_events'):
        op.create_table('notification_events',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('owner_id', sa.Integer(), nullable=False),
        sa.Column('event_type', sa.String(length=40), nullable=False),
        sa.Column('dedup_key', sa.String(length=64), nullable=False),
        sa.Column('scope', sa.String(length=100), nullable=False),
        sa.Column('context_json', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['owner_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('dedup_key')
        )
        op.create_index(op.f('ix_notification_events_created_at'), 'notification_events', ['created_at'], unique=False)
        op.create_index(op.f('ix_notification_events_owner_id'), 'notification_events', ['owner_id'], unique=False)
        op.create_index(op.f('ix_notification_events_scope'), 'notification_events', ['scope'], unique=False)
    if context.is_offline_mode() or not sa.inspect(op.get_bind()).has_table('notification_preferences'):
        op.create_table('notification_preferences',
        sa.Column('owner_id', sa.Integer(), nullable=False),
        sa.Column('enabled', sa.Boolean(), nullable=False),
        sa.Column('event_types', sa.Text(), nullable=False),
        sa.Column('response_time_threshold_ms', sa.Integer(), nullable=False),
        sa.Column('cooldown_minutes', sa.Integer(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['owner_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('owner_id')
        )
    if context.is_offline_mode() or not sa.inspect(op.get_bind()).has_table('notification_recipients'):
        op.create_table('notification_recipients',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('owner_id', sa.Integer(), nullable=False),
        sa.Column('email', sa.String(length=255), nullable=False),
        sa.Column('active', sa.Boolean(), nullable=False),
        sa.Column('verified_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('verification_hash', sa.String(length=64), nullable=False),
        sa.Column('verification_generation', sa.String(length=36), nullable=False),
        sa.Column('verification_expires_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('last_verification_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('unsubscribe_generation', sa.String(length=36), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['owner_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('owner_id', 'email', name='uq_notification_recipient_email')
        )
        op.create_index(op.f('ix_notification_recipients_owner_id'), 'notification_recipients', ['owner_id'], unique=False)
    if context.is_offline_mode() or not sa.inspect(op.get_bind()).has_table('notification_deliveries'):
        op.create_table('notification_deliveries',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('owner_id', sa.Integer(), nullable=False),
        sa.Column('event_id', sa.Integer(), nullable=False),
        sa.Column('recipient_id', sa.Integer(), nullable=False),
        sa.Column('recipient_fingerprint', sa.String(length=64), nullable=False),
        sa.Column('state', sa.String(length=20), nullable=False),
        sa.Column('attempts', sa.Integer(), nullable=False),
        sa.Column('next_retry_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('claimed_until', sa.DateTime(timezone=True), nullable=True),
        sa.Column('claim_token', sa.String(length=36), nullable=False),
        sa.Column('failure_reason', sa.String(length=200), nullable=False),
        sa.Column('provider_id', sa.String(length=100), nullable=False),
        sa.Column('sender', sa.String(length=255), nullable=False),
        sa.Column('reply_to', sa.String(length=255), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('sent_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['event_id'], ['notification_events.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['owner_id'], ['users.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['recipient_id'], ['notification_recipients.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('event_id', 'recipient_id', name='uq_notification_event_recipient')
        )
        op.create_index(op.f('ix_notification_deliveries_next_retry_at'), 'notification_deliveries', ['next_retry_at'], unique=False)
        op.create_index(op.f('ix_notification_deliveries_owner_id'), 'notification_deliveries', ['owner_id'], unique=False)
        op.create_index(op.f('ix_notification_deliveries_state'), 'notification_deliveries', ['state'], unique=False)
    if context.is_offline_mode() or not sa.inspect(op.get_bind()).has_table('notification_attempts'):
        op.create_table('notification_attempts',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('owner_id', sa.Integer(), nullable=False),
        sa.Column('delivery_id', sa.Integer(), nullable=False),
        sa.Column('attempt_number', sa.Integer(), nullable=False),
        sa.Column('state', sa.String(length=20), nullable=False),
        sa.Column('reason', sa.String(length=200), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['delivery_id'], ['notification_deliveries.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['owner_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('delivery_id', 'attempt_number', name='uq_notification_delivery_attempt')
        )
        op.create_index(op.f('ix_notification_attempts_delivery_id'), 'notification_attempts', ['delivery_id'], unique=False)
        op.create_index(op.f('ix_notification_attempts_owner_id'), 'notification_attempts', ['owner_id'], unique=False)


def downgrade():
    op.drop_table('notification_attempts')
    op.drop_table('notification_deliveries')
    op.drop_table('notification_recipients')
    op.drop_table('notification_preferences')
    op.drop_table('notification_events')
    op.drop_table('notification_counters')
