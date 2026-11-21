from utils import put_into_buffer
import pandas as pd
import config
import time

def online_thread(buffer, stop_event, file_path, data_loaded, state,stream_speed=50):
    try:
        current_speed = state.get("speed", stream_speed)
        print(f"Online Stream Speed initialized at: {current_speed} transactions/second")

        for chunk in pd.read_csv(
            file_path,
            chunksize=500,
            parse_dates=["event_time"]
        ):
            print("Loading online data into stream buffer")
            
            for record in chunk.itertuples(index=False, name=None):
                if stop_event.is_set():
                    return

                # If paused (e.g. user selected 'periodic' mode)
                if state:
                    pause_event = state.get("online_pause_event")
                    if pause_event:
                        while not pause_event.is_set() and not stop_event.is_set():
                            time.sleep(0.2)
                        if stop_event.is_set():
                            return

                    speed = state.get("speed", stream_speed)
                else:
                    speed = current_speed
                    
                interval = 1.0 / max(speed, 1)

                # Put transaction into stream buffer (Top priority: 1)
                inserted = put_into_buffer(buffer, record, stop_event, priority=config.ONLINE_PRIORITY)

                if not inserted:
                    return

                # Control transaction arrival rate
                if stop_event.wait(interval):
                    return

        print("Online CSV processing completed.")
        data_loaded.set()

    except Exception as e:
        print("Online Thread Error:", e)

    finally:
        print("Online Thread Stopped")
