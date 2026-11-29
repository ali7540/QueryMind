import asyncio

import asyncpg

from app.core.config import get_settings


async def scale_up_olist(*, target_orders: int = 1_000_000) -> None:
    """Optional local-only script to synthesize extra order rows up to target_orders."""
    settings = get_settings()
    dsn = settings.admin_database_url.replace("postgresql+asyncpg://", "postgresql://")
    conn = await asyncpg.connect(dsn)
    try:
        current = int((await conn.fetchval("SELECT COUNT(*) FROM olist.orders")) or 0)
        print(f"Current olist.orders rows: {current:,}")
        if current >= target_orders:
            print("Already at or above target.")
            return

        to_add = target_orders - current
        print(f"Synthesizing {to_add:,} orders...")
        await conn.execute(
            """
            INSERT INTO olist.orders (
                order_id, customer_id, order_status, order_purchase_timestamp,
                order_approved_at, order_delivered_carrier_date,
                order_delivered_customer_date, order_estimated_delivery_date
            )
            SELECT
                'scale_' || g::text,
                o.customer_id,
                o.order_status,
                o.order_purchase_timestamp,
                o.order_approved_at,
                o.order_delivered_carrier_date,
                o.order_delivered_customer_date,
                o.order_estimated_delivery_date
            FROM generate_series(1, $1) AS g
            CROSS JOIN LATERAL (
                SELECT customer_id, order_status, order_purchase_timestamp,
                       order_approved_at, order_delivered_carrier_date,
                       order_delivered_customer_date, order_estimated_delivery_date
                FROM olist.orders
                WHERE order_id NOT LIKE 'scale_%'
                LIMIT 1
            ) AS o
            ON CONFLICT (order_id) DO NOTHING
            """,
            to_add,
        )
        new_count = int((await conn.fetchval("SELECT COUNT(*) FROM olist.orders")) or 0)
        print(f"New olist.orders rows: {new_count:,}")
    finally:
        await conn.close()


if __name__ == "__main__":
    asyncio.run(scale_up_olist())
