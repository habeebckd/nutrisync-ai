"""initial schema

Revision ID: 0001
Revises:
Create Date: 2026-12-02 12:44:27.763582

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql
revision: str = '0001'
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table('allergen_synonyms',
    sa.Column('allergen_code', sa.String(length=32), nullable=False),
    sa.Column('term', sa.String(length=100), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_allergen_synonyms')),
    sa.UniqueConstraint('allergen_code', 'term', name=op.f('uq_allergen_synonyms_allergen_code_term'))
    )
    with op.batch_alter_table('allergen_synonyms', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_allergen_synonyms_allergen_code'), ['allergen_code'], unique=False)

    op.create_table('audit_logs',
    sa.Column('actor_user_id', sa.Uuid(), nullable=True),
    sa.Column('action', sa.String(length=64), nullable=False),
    sa.Column('entity', sa.String(length=64), nullable=True),
    sa.Column('entity_id', sa.String(length=64), nullable=True),
    sa.Column('metadata', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=False),
    sa.Column('ip_hash', sa.String(length=64), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_audit_logs'))
    )
    with op.batch_alter_table('audit_logs', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_audit_logs_action'), ['action'], unique=False)
        batch_op.create_index(batch_op.f('ix_audit_logs_actor_user_id'), ['actor_user_id'], unique=False)

    op.create_table('feature_flags',
    sa.Column('key', sa.String(length=64), nullable=False),
    sa.Column('enabled', sa.Boolean(), nullable=False),
    sa.Column('description', sa.String(length=500), nullable=True),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.PrimaryKeyConstraint('key', name=op.f('pk_feature_flags'))
    )
    op.create_table('foods',
    sa.Column('name', sa.String(length=200), nullable=False),
    sa.Column('slug', sa.String(length=200), nullable=False),
    sa.Column('category', sa.String(length=50), nullable=False),
    sa.Column('cuisine', sa.String(length=50), nullable=True),
    sa.Column('diet_type', sa.String(length=16), nullable=False),
    sa.Column('state', sa.String(length=16), nullable=False),
    sa.Column('kcal_100g', sa.Float(), nullable=True),
    sa.Column('protein_100g', sa.Float(), nullable=True),
    sa.Column('carbs_100g', sa.Float(), nullable=True),
    sa.Column('fat_100g', sa.Float(), nullable=True),
    sa.Column('fibre_100g', sa.Float(), nullable=True),
    sa.Column('sodium_mg_100g', sa.Float(), nullable=True),
    sa.Column('sugar_100g', sa.Float(), nullable=True),
    sa.Column('data_source', sa.String(length=64), nullable=False),
    sa.Column('source_ref', sa.String(length=500), nullable=True),
    sa.Column('confidence', sa.String(length=16), nullable=False),
    sa.Column('allergen_status', sa.String(length=16), nullable=False),
    sa.Column('verified_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('is_active', sa.Boolean(), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_foods')),
    sa.UniqueConstraint('slug', name=op.f('uq_foods_slug'))
    )
    with op.batch_alter_table('foods', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_foods_category'), ['category'], unique=False)
        batch_op.create_index(batch_op.f('ix_foods_name'), ['name'], unique=False)

    op.create_table('users',
    sa.Column('email', sa.String(length=320), nullable=False),
    sa.Column('password_hash', sa.String(length=255), nullable=False),
    sa.Column('full_name', sa.String(length=200), nullable=False),
    sa.Column('role', sa.String(length=32), nullable=False),
    sa.Column('is_active', sa.Boolean(), nullable=False),
    sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_users'))
    )
    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_users_email'), ['email'], unique=True)

    op.create_table('ai_usage',
    sa.Column('user_id', sa.Uuid(), nullable=True),
    sa.Column('provider', sa.String(length=32), nullable=False),
    sa.Column('model', sa.String(length=64), nullable=False),
    sa.Column('input_tokens', sa.Integer(), nullable=False),
    sa.Column('output_tokens', sa.Integer(), nullable=False),
    sa.Column('cost_usd', sa.Float(), nullable=False),
    sa.Column('tool_calls', sa.Integer(), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_ai_usage_user_id_users'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_ai_usage'))
    )
    with op.batch_alter_table('ai_usage', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_ai_usage_user_id'), ['user_id'], unique=False)

    op.create_table('body_metrics',
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('recorded_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('weight_kg', sa.Float(), nullable=True),
    sa.Column('steps', sa.Integer(), nullable=True),
    sa.Column('active_minutes', sa.Integer(), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_body_metrics_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_body_metrics'))
    )
    with op.batch_alter_table('body_metrics', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_body_metrics_user_id'), ['user_id'], unique=False)

    op.create_table('consents',
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('consent_type', sa.String(length=32), nullable=False),
    sa.Column('version', sa.String(length=32), nullable=False),
    sa.Column('granted_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_consents_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_consents'))
    )
    with op.batch_alter_table('consents', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_consents_user_id'), ['user_id'], unique=False)

    op.create_table('favourite_meals',
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('name', sa.String(length=200), nullable=False),
    sa.Column('items', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_favourite_meals_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_favourite_meals'))
    )
    with op.batch_alter_table('favourite_meals', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_favourite_meals_user_id'), ['user_id'], unique=False)

    op.create_table('food_aliases',
    sa.Column('food_id', sa.Uuid(), nullable=False),
    sa.Column('alias', sa.String(length=200), nullable=False),
    sa.Column('language', sa.String(length=16), nullable=True),
    sa.Column('region', sa.String(length=64), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['food_id'], ['foods.id'], name=op.f('fk_food_aliases_food_id_foods'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_food_aliases'))
    )
    with op.batch_alter_table('food_aliases', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_food_aliases_food_id'), ['food_id'], unique=False)
    # Case-insensitive alias search ("dahi", "curd"). Functional index added by hand.
    op.create_index('ix_food_aliases_alias_lower', 'food_aliases', [sa.text('lower(alias)')], unique=False)

    op.create_table('food_allergens',
    sa.Column('food_id', sa.Uuid(), nullable=False),
    sa.Column('allergen_code', sa.String(length=32), nullable=False),
    sa.Column('presence', sa.String(length=16), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['food_id'], ['foods.id'], name=op.f('fk_food_allergens_food_id_foods'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_food_allergens')),
    sa.UniqueConstraint('food_id', 'allergen_code', name=op.f('uq_food_allergens_food_id_allergen_code'))
    )
    with op.batch_alter_table('food_allergens', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_food_allergens_food_id'), ['food_id'], unique=False)

    op.create_table('food_ingredients',
    sa.Column('food_id', sa.Uuid(), nullable=False),
    sa.Column('ingredient_name', sa.String(length=200), nullable=False),
    sa.Column('ingredient_food_id', sa.Uuid(), nullable=True),
    sa.Column('grams', sa.Float(), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['food_id'], ['foods.id'], name=op.f('fk_food_ingredients_food_id_foods'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['ingredient_food_id'], ['foods.id'], name=op.f('fk_food_ingredients_ingredient_food_id_foods'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_food_ingredients'))
    )
    with op.batch_alter_table('food_ingredients', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_food_ingredients_food_id'), ['food_id'], unique=False)

    op.create_table('food_logs',
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('food_id', sa.Uuid(), nullable=True),
    sa.Column('custom_name', sa.String(length=200), nullable=True),
    sa.Column('meal_period', sa.String(length=32), nullable=False),
    sa.Column('consumed_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('local_date', sa.Date(), nullable=False),
    sa.Column('quantity', sa.Float(), nullable=False),
    sa.Column('unit', sa.String(length=16), nullable=False),
    sa.Column('grams', sa.Float(), nullable=True),
    sa.Column('consumed_fraction', sa.Float(), nullable=False),
    sa.Column('source', sa.String(length=16), nullable=False),
    sa.Column('status', sa.String(length=16), nullable=False),
    sa.Column('kcal', sa.Float(), nullable=True),
    sa.Column('protein_g', sa.Float(), nullable=True),
    sa.Column('carbs_g', sa.Float(), nullable=True),
    sa.Column('fat_g', sa.Float(), nullable=True),
    sa.Column('fibre_g', sa.Float(), nullable=True),
    sa.Column('confidence', sa.String(length=16), nullable=False),
    sa.Column('nutrition_snapshot', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['food_id'], ['foods.id'], name=op.f('fk_food_logs_food_id_foods'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_food_logs_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_food_logs'))
    )
    with op.batch_alter_table('food_logs', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_food_logs_user_id'), ['user_id'], unique=False)
        batch_op.create_index('ix_food_logs_user_id_local_date', ['user_id', 'local_date'], unique=False)

    op.create_table('food_servings',
    sa.Column('food_id', sa.Uuid(), nullable=False),
    sa.Column('unit', sa.String(length=16), nullable=False),
    sa.Column('label', sa.String(length=100), nullable=False),
    sa.Column('grams', sa.Float(), nullable=False),
    sa.Column('is_default', sa.Boolean(), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['food_id'], ['foods.id'], name=op.f('fk_food_servings_food_id_foods'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_food_servings'))
    )
    with op.batch_alter_table('food_servings', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_food_servings_food_id'), ['food_id'], unique=False)

    op.create_table('grocery_lists',
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('title', sa.String(length=200), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_grocery_lists_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_grocery_lists'))
    )
    with op.batch_alter_table('grocery_lists', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_grocery_lists_user_id'), ['user_id'], unique=False)

    op.create_table('health_profiles',
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('consent_given_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('consent_version', sa.String(length=32), nullable=True),
    sa.Column('conditions_enc', sa.Text(), nullable=True),
    sa.Column('medications_enc', sa.Text(), nullable=True),
    sa.Column('clinician_instructions_enc', sa.Text(), nullable=True),
    sa.Column('is_pregnant', sa.Boolean(), nullable=False),
    sa.Column('is_breastfeeding', sa.Boolean(), nullable=False),
    sa.Column('eating_disorder_history', sa.Boolean(), nullable=False),
    sa.Column('requires_supervision', sa.Boolean(), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_health_profiles_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('user_id', name=op.f('pk_health_profiles'))
    )
    op.create_table('meal_plans',
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('week_start', sa.Date(), nullable=False),
    sa.Column('status', sa.String(length=16), nullable=False),
    sa.Column('notes', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_meal_plans_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_meal_plans'))
    )
    with op.batch_alter_table('meal_plans', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_meal_plans_user_id'), ['user_id'], unique=False)

    op.create_table('meal_schedules',
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('meal_period', sa.String(length=32), nullable=False),
    sa.Column('start_time', sa.Time(), nullable=False),
    sa.Column('end_time', sa.Time(), nullable=False),
    sa.Column('enabled', sa.Boolean(), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_meal_schedules_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_meal_schedules')),
    sa.UniqueConstraint('user_id', 'meal_period', name=op.f('uq_meal_schedules_user_id_meal_period'))
    )
    with op.batch_alter_table('meal_schedules', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_meal_schedules_user_id'), ['user_id'], unique=False)

    op.create_table('notification_preferences',
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('meal_reminders', sa.Boolean(), nullable=False),
    sa.Column('water_reminders', sa.Boolean(), nullable=False),
    sa.Column('daily_summary', sa.Boolean(), nullable=False),
    sa.Column('quiet_start', sa.Time(), nullable=True),
    sa.Column('quiet_end', sa.Time(), nullable=True),
    sa.Column('max_per_day', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_notification_preferences_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('user_id', name=op.f('pk_notification_preferences'))
    )
    op.create_table('nutrition_targets',
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('version', sa.Integer(), nullable=False),
    sa.Column('effective_from', sa.DateTime(timezone=True), nullable=False),
    sa.Column('formula', sa.String(length=32), nullable=False),
    sa.Column('inputs', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=False),
    sa.Column('assumptions', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=False),
    sa.Column('bmr_kcal', sa.Float(), nullable=True),
    sa.Column('tdee_kcal', sa.Float(), nullable=True),
    sa.Column('energy_kcal', sa.Float(), nullable=False),
    sa.Column('protein_g', sa.Float(), nullable=False),
    sa.Column('carbs_g', sa.Float(), nullable=False),
    sa.Column('fat_g', sa.Float(), nullable=False),
    sa.Column('fibre_g', sa.Float(), nullable=False),
    sa.Column('water_ml', sa.Float(), nullable=False),
    sa.Column('restricted', sa.Boolean(), nullable=False),
    sa.Column('restriction_reason', sa.String(length=500), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_nutrition_targets_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_nutrition_targets')),
    sa.UniqueConstraint('user_id', 'version', name=op.f('uq_nutrition_targets_user_id_version'))
    )
    with op.batch_alter_table('nutrition_targets', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_nutrition_targets_user_id'), ['user_id'], unique=False)

    op.create_table('orders',
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('provider', sa.String(length=32), nullable=False),
    sa.Column('external_order_id', sa.String(length=128), nullable=True),
    sa.Column('idempotency_key', sa.String(length=128), nullable=True),
    sa.Column('status', sa.String(length=32), nullable=False),
    sa.Column('items', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=False),
    sa.Column('delivery_address_label', sa.String(length=100), nullable=True),
    sa.Column('total_inr', sa.Numeric(precision=10, scale=2, asdecimal=False), nullable=False),
    sa.Column('payment_method', sa.String(length=32), nullable=True),
    sa.Column('is_mock', sa.Boolean(), nullable=False),
    sa.Column('confirmed_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('consumption_logged_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_orders_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_orders')),
    sa.UniqueConstraint('user_id', 'idempotency_key', name=op.f('uq_orders_user_id_idempotency_key'))
    )
    with op.batch_alter_table('orders', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_orders_user_id'), ['user_id'], unique=False)

    op.create_table('pantry_items',
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('food_id', sa.Uuid(), nullable=True),
    sa.Column('name', sa.String(length=200), nullable=False),
    sa.Column('quantity', sa.Float(), nullable=True),
    sa.Column('unit', sa.String(length=16), nullable=True),
    sa.Column('expires_on', sa.Date(), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['food_id'], ['foods.id'], name=op.f('fk_pantry_items_food_id_foods'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_pantry_items_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_pantry_items'))
    )
    with op.batch_alter_table('pantry_items', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_pantry_items_user_id'), ['user_id'], unique=False)

    op.create_table('profiles',
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('birth_date', sa.Date(), nullable=True),
    sa.Column('sex_for_calculation', sa.String(length=16), nullable=True),
    sa.Column('height_cm', sa.Float(), nullable=True),
    sa.Column('weight_kg', sa.Float(), nullable=True),
    sa.Column('target_weight_kg', sa.Float(), nullable=True),
    sa.Column('activity_level', sa.String(length=32), nullable=True),
    sa.Column('exercise_days_per_week', sa.Integer(), nullable=True),
    sa.Column('goal', sa.String(length=32), nullable=True),
    sa.Column('diet_type', sa.String(length=16), nullable=True),
    sa.Column('cuisines', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=False),
    sa.Column('liked_foods', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=False),
    sa.Column('disliked_foods', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=False),
    sa.Column('timezone', sa.String(length=64), nullable=True),
    sa.Column('city', sa.String(length=120), nullable=True),
    sa.Column('budget_per_day_inr', sa.Float(), nullable=True),
    sa.Column('can_cook', sa.Boolean(), nullable=True),
    sa.Column('cooking_time_minutes', sa.Integer(), nullable=True),
    sa.Column('wake_time', sa.Time(), nullable=True),
    sa.Column('sleep_time', sa.Time(), nullable=True),
    sa.Column('work_schedule', sa.String(length=16), nullable=True),
    sa.Column('onboarding_step', sa.String(length=64), nullable=True),
    sa.Column('onboarding_completed_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_profiles_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('user_id', name=op.f('pk_profiles'))
    )
    op.create_table('provider_connections',
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('provider', sa.String(length=32), nullable=False),
    sa.Column('status', sa.String(length=16), nullable=False),
    sa.Column('scopes', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=False),
    sa.Column('token_enc', sa.Text(), nullable=True),
    sa.Column('external_user_hash', sa.String(length=64), nullable=True),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_provider_connections_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_provider_connections')),
    sa.UniqueConstraint('user_id', 'provider', name=op.f('uq_provider_connections_user_id_provider'))
    )
    with op.batch_alter_table('provider_connections', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_provider_connections_user_id'), ['user_id'], unique=False)

    op.create_table('recipes',
    sa.Column('title', sa.String(length=200), nullable=False),
    sa.Column('slug', sa.String(length=200), nullable=False),
    sa.Column('description', sa.Text(), nullable=True),
    sa.Column('cuisine', sa.String(length=50), nullable=True),
    sa.Column('diet_type', sa.String(length=16), nullable=False),
    sa.Column('servings', sa.Integer(), nullable=False),
    sa.Column('prep_minutes', sa.Integer(), nullable=False),
    sa.Column('cook_minutes', sa.Integer(), nullable=False),
    sa.Column('meal_periods', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=False),
    sa.Column('equipment', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=False),
    sa.Column('steps', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=False),
    sa.Column('is_public', sa.Boolean(), nullable=False),
    sa.Column('owner_user_id', sa.Uuid(), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['owner_user_id'], ['users.id'], name=op.f('fk_recipes_owner_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_recipes')),
    sa.UniqueConstraint('slug', name=op.f('uq_recipes_slug'))
    )
    with op.batch_alter_table('recipes', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_recipes_owner_user_id'), ['owner_user_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_recipes_title'), ['title'], unique=False)

    op.create_table('refresh_tokens',
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('token_hash', sa.String(length=64), nullable=False),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('revoked_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_refresh_tokens_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_refresh_tokens')),
    sa.UniqueConstraint('token_hash', name=op.f('uq_refresh_tokens_token_hash'))
    )
    with op.batch_alter_table('refresh_tokens', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_refresh_tokens_user_id'), ['user_id'], unique=False)

    op.create_table('safety_rules',
    sa.Column('rule_type', sa.String(length=32), nullable=False),
    sa.Column('trigger', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=False),
    sa.Column('effect', sa.String(length=16), nullable=False),
    sa.Column('message', sa.Text(), nullable=False),
    sa.Column('source', sa.String(length=500), nullable=False),
    sa.Column('verified_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('version', sa.Integer(), nullable=False),
    sa.Column('status', sa.String(length=16), nullable=False),
    sa.Column('created_by', sa.Uuid(), nullable=True),
    sa.Column('approved_by', sa.Uuid(), nullable=True),
    sa.Column('approved_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['approved_by'], ['users.id'], name=op.f('fk_safety_rules_approved_by_users'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['created_by'], ['users.id'], name=op.f('fk_safety_rules_created_by_users'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_safety_rules'))
    )
    with op.batch_alter_table('safety_rules', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_safety_rules_status'), ['status'], unique=False)

    op.create_table('user_allergies',
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('allergen_code', sa.String(length=32), nullable=False),
    sa.Column('severity', sa.String(length=16), nullable=False),
    sa.Column('notes', sa.String(length=500), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_user_allergies_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_user_allergies')),
    sa.UniqueConstraint('user_id', 'allergen_code', name=op.f('uq_user_allergies_user_id_allergen_code'))
    )
    with op.batch_alter_table('user_allergies', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_user_allergies_user_id'), ['user_id'], unique=False)

    op.create_table('water_logs',
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('amount_ml', sa.Integer(), nullable=False),
    sa.Column('logged_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('local_date', sa.Date(), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_water_logs_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_water_logs'))
    )
    with op.batch_alter_table('water_logs', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_water_logs_local_date'), ['local_date'], unique=False)
        batch_op.create_index(batch_op.f('ix_water_logs_user_id'), ['user_id'], unique=False)

    op.create_table('grocery_items',
    sa.Column('list_id', sa.Uuid(), nullable=False),
    sa.Column('food_id', sa.Uuid(), nullable=True),
    sa.Column('name', sa.String(length=200), nullable=False),
    sa.Column('quantity', sa.Float(), nullable=True),
    sa.Column('unit', sa.String(length=16), nullable=True),
    sa.Column('checked', sa.Boolean(), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['food_id'], ['foods.id'], name=op.f('fk_grocery_items_food_id_foods'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['list_id'], ['grocery_lists.id'], name=op.f('fk_grocery_items_list_id_grocery_lists'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_grocery_items'))
    )
    with op.batch_alter_table('grocery_items', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_grocery_items_list_id'), ['list_id'], unique=False)

    op.create_table('meal_plan_items',
    sa.Column('plan_id', sa.Uuid(), nullable=False),
    sa.Column('date', sa.Date(), nullable=False),
    sa.Column('meal_period', sa.String(length=32), nullable=False),
    sa.Column('recipe_id', sa.Uuid(), nullable=True),
    sa.Column('food_id', sa.Uuid(), nullable=True),
    sa.Column('servings', sa.Float(), nullable=False),
    sa.Column('details', sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), 'postgresql'), nullable=False),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['food_id'], ['foods.id'], name=op.f('fk_meal_plan_items_food_id_foods'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['plan_id'], ['meal_plans.id'], name=op.f('fk_meal_plan_items_plan_id_meal_plans'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['recipe_id'], ['recipes.id'], name=op.f('fk_meal_plan_items_recipe_id_recipes'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_meal_plan_items'))
    )
    with op.batch_alter_table('meal_plan_items', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_meal_plan_items_plan_id'), ['plan_id'], unique=False)

    op.create_table('recipe_ingredients',
    sa.Column('recipe_id', sa.Uuid(), nullable=False),
    sa.Column('food_id', sa.Uuid(), nullable=False),
    sa.Column('grams', sa.Float(), nullable=False),
    sa.Column('note', sa.String(length=200), nullable=True),
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.ForeignKeyConstraint(['food_id'], ['foods.id'], name=op.f('fk_recipe_ingredients_food_id_foods'), ondelete='RESTRICT'),
    sa.ForeignKeyConstraint(['recipe_id'], ['recipes.id'], name=op.f('fk_recipe_ingredients_recipe_id_recipes'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_recipe_ingredients'))
    )
    with op.batch_alter_table('recipe_ingredients', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_recipe_ingredients_food_id'), ['food_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_recipe_ingredients_recipe_id'), ['recipe_id'], unique=False)



def downgrade() -> None:
    with op.batch_alter_table('recipe_ingredients', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_recipe_ingredients_recipe_id'))
        batch_op.drop_index(batch_op.f('ix_recipe_ingredients_food_id'))

    op.drop_table('recipe_ingredients')
    with op.batch_alter_table('meal_plan_items', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_meal_plan_items_plan_id'))

    op.drop_table('meal_plan_items')
    with op.batch_alter_table('grocery_items', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_grocery_items_list_id'))

    op.drop_table('grocery_items')
    with op.batch_alter_table('water_logs', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_water_logs_user_id'))
        batch_op.drop_index(batch_op.f('ix_water_logs_local_date'))

    op.drop_table('water_logs')
    with op.batch_alter_table('user_allergies', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_user_allergies_user_id'))

    op.drop_table('user_allergies')
    with op.batch_alter_table('safety_rules', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_safety_rules_status'))

    op.drop_table('safety_rules')
    with op.batch_alter_table('refresh_tokens', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_refresh_tokens_user_id'))

    op.drop_table('refresh_tokens')
    with op.batch_alter_table('recipes', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_recipes_title'))
        batch_op.drop_index(batch_op.f('ix_recipes_owner_user_id'))

    op.drop_table('recipes')
    with op.batch_alter_table('provider_connections', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_provider_connections_user_id'))

    op.drop_table('provider_connections')
    op.drop_table('profiles')
    with op.batch_alter_table('pantry_items', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_pantry_items_user_id'))

    op.drop_table('pantry_items')
    with op.batch_alter_table('orders', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_orders_user_id'))

    op.drop_table('orders')
    with op.batch_alter_table('nutrition_targets', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_nutrition_targets_user_id'))

    op.drop_table('nutrition_targets')
    op.drop_table('notification_preferences')
    with op.batch_alter_table('meal_schedules', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_meal_schedules_user_id'))

    op.drop_table('meal_schedules')
    with op.batch_alter_table('meal_plans', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_meal_plans_user_id'))

    op.drop_table('meal_plans')
    op.drop_table('health_profiles')
    with op.batch_alter_table('grocery_lists', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_grocery_lists_user_id'))

    op.drop_table('grocery_lists')
    with op.batch_alter_table('food_servings', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_food_servings_food_id'))

    op.drop_table('food_servings')
    with op.batch_alter_table('food_logs', schema=None) as batch_op:
        batch_op.drop_index('ix_food_logs_user_id_local_date')
        batch_op.drop_index(batch_op.f('ix_food_logs_user_id'))

    op.drop_table('food_logs')
    with op.batch_alter_table('food_ingredients', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_food_ingredients_food_id'))

    op.drop_table('food_ingredients')
    with op.batch_alter_table('food_allergens', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_food_allergens_food_id'))

    op.drop_table('food_allergens')
    op.drop_index('ix_food_aliases_alias_lower', table_name='food_aliases')
    with op.batch_alter_table('food_aliases', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_food_aliases_food_id'))

    op.drop_table('food_aliases')
    with op.batch_alter_table('favourite_meals', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_favourite_meals_user_id'))

    op.drop_table('favourite_meals')
    with op.batch_alter_table('consents', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_consents_user_id'))

    op.drop_table('consents')
    with op.batch_alter_table('body_metrics', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_body_metrics_user_id'))

    op.drop_table('body_metrics')
    with op.batch_alter_table('ai_usage', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_ai_usage_user_id'))

    op.drop_table('ai_usage')
    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_users_email'))

    op.drop_table('users')
    with op.batch_alter_table('foods', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_foods_name'))
        batch_op.drop_index(batch_op.f('ix_foods_category'))

    op.drop_table('foods')
    op.drop_table('feature_flags')
    with op.batch_alter_table('audit_logs', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_audit_logs_actor_user_id'))
        batch_op.drop_index(batch_op.f('ix_audit_logs_action'))

    op.drop_table('audit_logs')
    with op.batch_alter_table('allergen_synonyms', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_allergen_synonyms_allergen_code'))

    op.drop_table('allergen_synonyms')
