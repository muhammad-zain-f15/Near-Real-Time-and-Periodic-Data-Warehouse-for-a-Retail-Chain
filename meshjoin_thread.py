from collections import deque, defaultdict
import config
import pandas as pd
import math
import hashlib
import queue  
from loading import load_into_dw
class HashTable:
    """
    Hash table H. Holds the ACTUAL transactions (stored once).
    It is a multi-map: many transactions can share one join attribute.
    """

    def __init__(self):
        self.by_customer = defaultdict(list)   # customer_id -> [transactions]
        self.by_product = defaultdict(list)    # product_id  -> [transactions]
        self.size = 0

    def insert(self, txn):
        self.by_customer[txn["customer_id"]].append(txn)
        self.by_product[txn["product_id"]].append(txn)
        self.size += 1

    def remove_chunk(self, node):
        """
        Follow the queue node's pointers (join keys) into H, remove that
        chunk's transactions from both indexes, and return them.
        """
        removed = []

        for cid in node.customer_keys:
            bucket = self.by_customer[cid]
            keep = []
            for txn in bucket:
                if txn["chunk_id"] == node.chunk_id:
                    removed.append(txn)
                else:
                    keep.append(txn)
            if keep:
                self.by_customer[cid] = keep
            else:
                del self.by_customer[cid]

        for pid in node.product_keys:
            bucket = self.by_product[pid]
            keep = [t for t in bucket if t["chunk_id"] != node.chunk_id]
            if keep:
                self.by_product[pid] = keep
            else:
                del self.by_product[pid]

        self.size -= len(removed)
        return removed

class QueueNode:
    def __init__(self,chunk_id,customer_partition,product_partition):
        self.chunk_id = chunk_id
        self.customer_keys = set()
        self.product_keys = set()
        self.customer_partition_remaining = customer_partition
        self.product_partition_remaining = product_partition

    def insert(self,txn):
        self.customer_keys.add(txn["customer_id"])
        self.product_keys.add(txn["product_id"])

    def decrease_partition_count(self):
        self.customer_partition_remaining -=1 
        self.product_partition_remaining -=1
    
    def finished(self):
        return self.customer_partition_remaining <= 0 and self.product_partition_remaining <= 0

store_list = pd.DataFrame({
    "store_id": [1, 2, 3, 4, 5],
    "store_name": ["Online", "London Bridge", "Manchester Arndale",
                   "Birmingham Bullring", "Edinburgh Princes"],
    "city": ["Web", "London", "Manchester", "Birmingham", "Edinburgh"]
})

def make_transaction(record, chunk_id):
    """
    Turn a raw stream tuple into the ONE stored copy of the transaction.
    Attribute columns start empty and are filled in place by the joins.
    Types are normalised so they match the Master Data (int / text).
    """
    txn = {
        "sales_key": int(record[0]),
        "transaction_id": int(record[1]),
        "customer_id": int(record[2]),
        "product_id": str(record[3]),
        "quantity": record[4],
        "unit_price": record[5],
        "event_time": record[6],
        "sales_mode": record[7],
        "chunk_id": chunk_id,          # which chunk this transaction belongs to
    }

    for col in config.CUSTOMER_ATTRS + config.PRODUCT_ATTRS:
        txn[col] = None

    return txn

def get_partition_count(file_path):
    total_rows = sum(
        len(chunk)
        for chunk in pd.read_csv(file_path, chunksize=config.PARTITION_SIZE)
    )

    return math.ceil(total_rows / config.PARTITION_SIZE)

def read_partition(file_path, partition_no, dtype=None):
    skip_rows = partition_no * config.PARTITION_SIZE

    partition = pd.read_csv(
        file_path,
        skiprows=range(1, skip_rows + 1),
        nrows=config.PARTITION_SIZE,
        dtype=dtype
    )
    

    return partition.to_dict(orient="records")

def stable(text, n):
    md5_hash = hashlib.md5(str(text).encode("utf-8")).hexdigest()
    return int(md5_hash[:8], 16) % n


def get_store_id(transaction_id, sales_mode):
    """Section 5.4.2: online cart -> store 1; store cart -> 2 + (MD5 % 4)."""
    if sales_mode == "Online":
        return 1
    return 2 + stable(transaction_id, 4)

def consolidate(completed):
    """
    Build the consolidated tuples for transactions that finished BOTH passes:
    compute store_id, join with store_list (in memory), compute revenue.
    """
    df = pd.DataFrame(completed).drop(columns=["chunk_id"])

    df["store_id"] = [
        get_store_id(tid, mode)
        for tid, mode in zip(df["transaction_id"], df["sales_mode"])
    ]

    df = df.merge(store_list, on="store_id", how="left")

    # SALE = quantity x price, stored on the fact as revenue (Section 6.2)
    df["revenue"] = df["quantity"] * df["unit_price"]

    null_supplier = df[df["supplier_id"].isna()]
    if not null_supplier.empty:
        print(f"WARNING: {len(null_supplier)} rows have NULL supplier_id")
        print(null_supplier[config.CUSTOMER_ATTRS].head())
    return df




def meshjoin_thread(buffer, stop_event, online_data_loaded, periodic_data_loaded, state=None):

        customer_partition_count = get_partition_count(config.CUSTOMER_MASTER_FILE)
        product_partition_count = get_partition_count(config.PRODUCT_MASTER_FILE)

        print("Customer Partitions:", customer_partition_count)
        print("Product Partitions:", product_partition_count)

        H = HashTable()          # actual transactions
        chunk_queue = deque()    # ChunkNodes (pointers only); oldest on the left

        customer_partition_no = 0
        product_partition_no = 0
        chunk_id = 0

        while (not online_data_loaded.is_set() or not periodic_data_loaded.is_set() or chunk_queue or not buffer.empty()) and not stop_event.is_set():

            if state is not None:
                state["h_size"] = H.size

            print(f"customer_partition no = {customer_partition_no}, product partition no ={product_partition_no}")

            customer_partition = read_partition(
                config.CUSTOMER_MASTER_FILE,
                customer_partition_no
            )

            # STEP 2a: Read next product partition
            product_partition = read_partition(
                config.PRODUCT_MASTER_FILE,
                product_partition_no,
                dtype={"product_id": str}
            )

            node = QueueNode(chunk_id,customer_partition_count,product_partition_count)

            taken = 0

            while taken < config.CHUNK_SIZE:
                try:
                    item = buffer.get(timeout=2)
                except queue.Empty:
                    break

                # Extract the record tuple from PriorityQueue entry (priority, count, record)
                if isinstance(item, tuple) and len(item) == 3 and isinstance(item[0], int) and isinstance(item[1], int):
                    record = item[2]
                elif isinstance(item, tuple) and len(item) == 2 and isinstance(item[0], int):
                    record = item[1]
                else:
                    record = item

                txn = make_transaction(record, chunk_id)
                H.insert(txn)
                node.insert(txn)
                taken += 1

            if taken:
                print("No of transactions taken, ", taken)
                print("Loading chunkqueue node id = ",chunk_id)
                chunk_queue.append(node)
                chunk_id += 1

            # STEP 3a: customer pass - probe H with each customer tuple
            for customer in customer_partition:
                cid = int(customer["customer_id"])
                matches = H.by_customer.get(cid)
                if matches:
                    attrs = {c: customer[c] for c in config.CUSTOMER_ATTRS}
                    for txn in matches:
                        txn.update(attrs)

            # STEP 3b: product pass - probe H with each product tuple
                    
            for product in product_partition:
                pid = str(product["product_id"])
                matches = H.by_product.get(pid)
                if matches:
                    attrs = {c: product[c] for c in config.PRODUCT_ATTRS}
                    for txn in matches:
                        txn.update(attrs)
                

            for node in chunk_queue:
                node.decrease_partition_count()

            if chunk_queue and chunk_queue[0].finished():
                done_node = chunk_queue.popleft()
                completed = H.remove_chunk(done_node)
                if state is not None:
                    state["h_size"] = H.size
                df = consolidate(completed)
                load_into_dw(df)
                print(f"{len(df)} records are enriched. chunk id ={done_node.chunk_id}")

            customer_partition_no = (customer_partition_no + 1) % customer_partition_count
            product_partition_no = (product_partition_no + 1) % product_partition_count



            

            
    





    


