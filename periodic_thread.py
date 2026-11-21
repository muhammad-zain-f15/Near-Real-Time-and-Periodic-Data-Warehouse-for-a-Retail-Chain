from database import get_connection
from utils import put_into_buffer
import config
import time


def shed_records(cursor, connection, records):
    """Save shed periodic transactions directly to the shed table on disk."""
    if not records:
        return
    query = """
        INSERT IGNORE INTO shed_periodic_sales (
            sales_key, transaction_id, customer_id, product_id, quantity,
            unit_price, event_time, sales_mode, reprocessed
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 0)
    """
    cursor.executemany(query, records)
    connection.commit()
    print(f"Load Shedding: Shed {len(records)} periodic transactions to disk.")


def recover_shed_records(cursor, connection, buffer, stop_event, limit=100):
    """
    Fetch un-reprocessed transactions from shed table and load them into
    the buffer with SHED_PRIORITY (3).
    """
    cursor.execute("""
        SELECT shed_id, sales_key, transaction_id, customer_id, product_id,
               quantity, unit_price, event_time, sales_mode
        FROM shed_periodic_sales
        WHERE reprocessed = 0
        ORDER BY event_time
        LIMIT %s
    """, (limit,))
    rows = cursor.fetchall()

    if not rows:
        return 0

    reprocessed_ids = []
    for row in rows:
        if stop_event.is_set():
            break
        shed_id = row[0]
        record = row[1:]
        inserted = put_into_buffer(buffer, record, stop_event, priority=config.SHED_PRIORITY)
        if inserted:
            reprocessed_ids.append(shed_id)
        else:
            break

    if reprocessed_ids:
        format_strings = ','.join(['%s'] * len(reprocessed_ids))
        cursor.execute(f"""
            UPDATE shed_periodic_sales
            SET reprocessed = 1
            WHERE shed_id IN ({format_strings})
        """, tuple(reprocessed_ids))
        connection.commit()
        print(f"Load Recovery: Re-admitted {len(reprocessed_ids)} shed transactions into buffer.")

    return len(reprocessed_ids)


def periodic_thread(buffer, stop_event, data_loaded, state, hour_seconds=60):

    connection = get_connection()
    cursor = connection.cursor()

    total_groups = 48

    # Record the starting time of the simulation
    simulation_start = time.monotonic()

    try:

        for group_no in range(total_groups):

            if stop_event.is_set():
                break

            # If periodic extraction is paused (e.g. user selected 'online' mode)
            if state:
                pause_event = state.get("periodic_pause_event")
                if pause_event:
                    while not pause_event.is_set() and not stop_event.is_set():
                        time.sleep(0.5)
                    if stop_event.is_set():
                        break

            # Group 0 starts immediately.
            # Every subsequent group starts at its scheduled hour.
            scheduled_time = simulation_start + (
                group_no * hour_seconds
            )

            remaining_time = scheduled_time - time.monotonic()

            if remaining_time > 0:
                if stop_event.wait(remaining_time):
                    break

            if state:
                pause_event = state.get("periodic_pause_event")
                if pause_event:
                    while not pause_event.is_set() and not stop_event.is_set():
                        time.sleep(0.5)
                    if stop_event.is_set():
                        break

            print(f"\nPeriodic Thread: Extracting Group {group_no}")

            # Fetch the complete unreleased group
            cursor.execute("""
                SELECT
                    sales_key, 
                    transaction_id,
                       customer_id,
                       product_id,
                       quantity,
                       unit_price,
                       event_time,
                       sales_mode
                FROM periodic_sales_data
                WHERE released_hour = %s
                  AND released = 0
            """, (group_no,))

            records = cursor.fetchall()

            if not records:
                print(f"Group {group_no}: No unreleased records")
                continue

            all_inserted = True
            to_shed = []
            print(f"Loading periodic data group no {group_no} (records: {len(records)})")

            speed_mode = state.get("speed_mode", "peak") if state else "peak"

            for record in records:
                if stop_event.is_set():
                    all_inserted = False
                    break

                qsize = buffer.qsize()

                # In peak mode, if buffer is crowded (>= HIGH_WATERMARK), shedding periodic data is allowed
                if speed_mode == "peak" and qsize >= config.BUFFER_HIGH_WATERMARK:
                    to_shed.append(record)
                else:
                    # In non-peak mode or when buffer has room, recover shed records if allowed
                    if speed_mode == "non-peak" and qsize < config.BUFFER_LOW_WATERMARK:
                        recover_shed_records(cursor, connection, buffer, stop_event, limit=10)

                    # Load periodic record into stream buffer (Priority 2)
                    inserted = put_into_buffer(buffer, record, stop_event, priority=config.PERIODIC_PRIORITY)
                    if not inserted:
                        to_shed.append(record)

            # Bulk insert any records that had to be shed
            if to_shed:
                shed_records(cursor, connection, to_shed)
        
            if all_inserted:
                print(
                    f"Periodic Thread: Group {group_no} "
                    f"loaded ({len(records)} transactions)"
                )
            else:
                print(
                    f"Periodic Thread: Group {group_no} "
                    "was not completely loaded."
                )
                break

        print("\nAll periodic groups processed. Checking for any remaining shed transactions...")
        # Drain any remaining shed transactions when running non-peak or buffer allows
        while not stop_event.is_set():
            speed_mode = state.get("speed_mode", "peak") if state else "peak"
            if speed_mode == "non-peak" or buffer.qsize() < config.BUFFER_LOW_WATERMARK:
                recovered = recover_shed_records(cursor, connection, buffer, stop_event, limit=50)
                if recovered == 0:
                    break
            time.sleep(1.0)

        data_loaded.set()

    except Exception as e:
        print("Periodic Thread Error:", e)

    finally:
        cursor.close()
        connection.close()
        print("Periodic Thread Stopped")