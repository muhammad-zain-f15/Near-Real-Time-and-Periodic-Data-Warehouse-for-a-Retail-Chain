import os
import sys
import queue
import getpass
import threading
from database import set_db_config, get_connection
import config
from online_thread import online_thread
from periodic_thread import periodic_thread
from meshjoin_thread import meshjoin_thread


def get_shed_disk_count():
    """Count non-reprocessed records in shed table."""
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM shed_periodic_sales WHERE reprocessed = 0")
        row = cursor.fetchone()
        count = row[0] if row else 0
        cursor.close()
        conn.close()
        return count
    except Exception:
        return 0


def main():
    print("=" * 65)
    print("  Retail Chain Data Warehouse - Near-Real-Time MESHJOIN ETL")
    print("=" * 65)

    # 1. Ask for database connection parameters and online file path at startup (Section 6)
    db_host = input("Enter Database Host [localhost]: ").strip() or "localhost"
    db_port = input("Enter Database Port [3306]: ").strip() or "3306"
    db_name = input("Enter Database Name [retail_db]: ").strip() or "retail_db"
    db_user = input("Enter Database User [root]: ").strip() or "root"
    db_pass = getpass.getpass("Enter Database Password: ")

    set_db_config(
        host=db_host,
        port=db_port,
        database=db_name,
        user=db_user,
        password=db_pass
    )

    # Verify DB connection
    try:
        test_conn = get_connection()
        test_conn.close()
        print("[+] Database connection established successfully.")
    except Exception as e:
        print(f"[-] Database connection failed: {e}")
        sys.exit(1)

    online_file = input(f"Enter path of the online file or press enter to use default: ").strip()
    if not online_file:
        online_file = config.ONLINE_SALES_STREAM_FILE

    if not os.path.exists(online_file):
        print(f"[-] Warning: File '{online_file}' not found. Please verify.")

    # 2. Print initial settings before threads start (Section 6)
    print("\n" + "-" * 65)
    print("Configuration & Initial Settings:")
    print(f"  Stream Arrival Modes : Peak ({config.PEAK_STREAM_SPEED} tps) | Non-Peak ({config.NON_PEAK_STREAM_SPEED} tps)")
    print(f"  Simulated Hour Scale : {config.HOUR_SECONDS} seconds make one hour")
    print(f"  Stream Buffer Limit  : {config.BUFFER_SIZE} transactions")
    print("-" * 65)

    # 3. Setup synchronization, queues, and runtime control state
    stop_event = threading.Event()
    online_data_loaded = threading.Event()
    periodic_data_loaded = threading.Event()

    online_pause_event = threading.Event()
    online_pause_event.set()  # set = running, clear = paused

    periodic_pause_event = threading.Event()
    periodic_pause_event.set()  # set = running, clear = paused

    stream_buffer = queue.PriorityQueue(maxsize=config.BUFFER_SIZE)

    # State dictionary shared between main thread and workers
    state = {
        "mode": "both",            # "both", "online", "periodic"
        "speed_mode": "peak",      # "peak", "non-peak"
        "speed": 60,
        "online_pause_event": online_pause_event,
        "periodic_pause_event": periodic_pause_event,
        "h_size": 0
    }

    # 4. Initialize and launch the three independent threads (Section 4.4)
    meshjoin_worker = threading.Thread(
        target=meshjoin_thread,
        args=(stream_buffer, stop_event, online_data_loaded, periodic_data_loaded, state),
        name="MeshJoinThread"
    )

    online_worker = threading.Thread(
        target=online_thread,
        args=(stream_buffer, stop_event, online_file, online_data_loaded, state),
        name="OnlineThread"
    )

    periodic_worker = threading.Thread(
        target=periodic_thread,
        args=(stream_buffer, stop_event, periodic_data_loaded, state, config.HOUR_SECONDS),
        name="PeriodicThread"
    )

    meshjoin_worker.start()
    online_worker.start()
    periodic_worker.start()

    print("\nAll threads started. You can now enter commands at any time:")
    print("Available commands: online | periodic | both | peak | non-peak | status | quit\n")

    # 5. Interactive command loop in main thread (Section 6.1)
    try:
        while not stop_event.is_set():
            # If all threads finished on their own
            if not meshjoin_worker.is_alive() and not online_worker.is_alive() and not periodic_worker.is_alive():
                print("\n[+] All worker threads have finished processing.")
                break

            try:
                cmd = input().strip().lower()
            except (EOFError, KeyboardInterrupt):
                cmd = "quit"

            if not cmd:
                continue

            if cmd == "online":
                state["mode"] = "online"
                online_pause_event.set()
                periodic_pause_event.clear()
                print("[Mode Switch] Mode changed to 'online'. Online stream only; periodic extraction paused.")

            elif cmd == "periodic":
                state["mode"] = "periodic"
                online_pause_event.clear()
                periodic_pause_event.set()
                print("[Mode Switch] Mode changed to 'periodic'. Periodic groups only; online stream reader paused.")

            elif cmd == "both":
                state["mode"] = "both"
                online_pause_event.set()
                periodic_pause_event.set()
                print("[Mode Switch] Mode changed to 'both'. Live transactions prioritized first.")

            elif cmd == "peak":
                state["speed_mode"] = "peak"
                state["speed"] = config.PEAK_STREAM_SPEED
                print(f"[Speed Switch] Mode set to 'peak'. Speed: {config.PEAK_STREAM_SPEED} tps. Shedding periodic data to disk is allowed.")

            elif cmd == "non-peak":
                state["speed_mode"] = "non-peak"
                state["speed"] = config.NON_PEAK_STREAM_SPEED
                print(f"[Speed Switch] Mode set to 'non-peak'. Speed: {config.NON_PEAK_STREAM_SPEED} tps. Processing shed transactions is allowed.")

            elif cmd == "status":
                shed_disk = get_shed_disk_count()
                print("\n" + "=" * 45)
                print("           SYSTEM STATUS REPORT")
                print("=" * 45)
                print(f"  Mode                      : {state['mode']}")
                print(f"  Speed Mode                : {state['speed_mode']} ({state['speed']} tps)")
                print(f"  Stream-Buffer Count       : {stream_buffer.qsize()} / {config.BUFFER_SIZE}")
                print(f"  Transactions in H         : {state.get('h_size', 0)}")
                print(f"  Transactions on Shed Disk : {shed_disk}")
                print("=" * 45 + "\n")

            elif cmd == "quit":
                print("\nStopping threads and exiting...")
                stop_event.set()
                # Ensure paused threads unblock to terminate cleanly
                online_pause_event.set()
                periodic_pause_event.set()
                break

            else:
                print(f"Unknown command: '{cmd}'. Supported commands: online, periodic, both, peak, non-peak, status, quit")

    except KeyboardInterrupt:
        print("\nStopping threads due to KeyboardInterrupt...")
        stop_event.set()
        online_pause_event.set()
        periodic_pause_event.set()

    # Wait for workers to cleanly shutdown
    online_worker.join()
    periodic_worker.join()
    meshjoin_worker.join()

    print("\nRemaining transactions in buffer:", stream_buffer.qsize())
    print("Execution completed.")


if __name__ == "__main__":
    main()
