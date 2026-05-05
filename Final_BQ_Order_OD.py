# %%
# %%
from google.cloud import bigquery
import pandas as pd
import numpy as np
import gspread
from oauth2client.service_account import ServiceAccountCredentials

# =================================================
# BIGQUERY CONNECTION
# =================================================
client_bq = bigquery.Client.from_service_account_json(
    "/home/ubuntu/Aman/BigQuery/Bigquery.json",
    project="ozitech"
)

print("BigQuery connection successful!")

# =================================================
# GOOGLE SHEETS AUTH (same as your code)
# =================================================
scope = [
    'https://spreadsheets.google.com/feeds',
    'https://www.googleapis.com/auth/drive'
]

credentials = ServiceAccountCredentials.from_json_keyfile_name(
    '/home/ubuntu/Aman/Aman.json',
    scope
)

gc = gspread.authorize(credentials)
spreadsheetId = '1rBwYIEGjgafCOIL-6CxAlUY1bouCFIljk49Hqigez9Y'

# =================================================
# CATEGORIES QUERY (BigQuery version)
# =================================================
queryCategories_query = """
SELECT 
    child.id AS category_id,
    child.name AS category_name,
    child.parent_id,
    COALESCE(parent.name, child.name) AS display_name
FROM `ozitech.prod_ozi_products.categories` AS child
LEFT JOIN `ozitech.prod_ozi_products.categories` AS parent
    ON child.parent_id = parent.id
"""

# Run query
df_CategoriesData = client_bq.query(
    queryCategories_query,
    location="asia-south1"
).to_dataframe()

# =================================================
# TRANSFORMATIONS (same logic)
# =================================================
df_CategoriesData['parent_id'] = np.where(
    df_CategoriesData['parent_id'] == 0,
    df_CategoriesData['category_id'],
    df_CategoriesData['parent_id']
)

df_CategoriesData = df_CategoriesData[
    ["category_id", "category_name", "parent_id", "display_name"]
]

# =================================================
# EXPORT
# =================================================
df_CategoriesData.to_csv('queryCategoriesNewBVN.csv', index=False)
df_CategoriesData
# print("CSV exported successfully!")

# %%
from google.cloud import bigquery
import pandas as pd
import numpy as np

client_bq = bigquery.Client.from_service_account_json(
    "/home/ubuntu/Aman/BigQuery/Bigquery.json",
    project="ozitech"
)

queryItems = """
SELECT 
    i.id,
    DATE(i.created_at) AS DateCreated,
    i.name,
    i.description,
    i.category_id,
    i.sku,
    i.product_id AS variant_id,
    i.order_count,
    i.stock,
    i.status,
    i.module_id,
    i.unit_id,
    1 AS skuCount,
    i.gender,
    i.age_group,
    i.try_and_buy,
    i.is_returnable,
    i.price,
    i.discount,

    -- variation fields
    JSON_VALUE(v, '$.type') AS vrnt_type,
    CAST(JSON_VALUE(v, '$.price') AS FLOAT64) AS vrnt_price,
    CAST(JSON_VALUE(v, '$.stock') AS INT64) AS vrnt_stock,
    JSON_VALUE(v, '$.sku') AS variation_sku,

    i.brand_name

FROM `ozitech.prod_ozi_products.items` i

LEFT JOIN UNNEST(
    IFNULL(JSON_EXTRACT_ARRAY(i.variations), [])
) AS v
"""
df_Items = client_bq.query(queryItems, location="asia-south1").to_dataframe()
df_Items = df_Items.replace([float('inf'), float('-inf')], None)

# fill only string columns
str_cols = df_Items.select_dtypes(include=['object']).columns
df_Items[str_cols] = df_Items[str_cols].fillna('')
df_Items["sku_RL"] = df_Items["sku"].copy()

df_Items["sku"] = np.where(
    (df_Items["variation_sku"].isnull()) | (df_Items["variation_sku"] == ''),
    df_Items["sku"],
    df_Items["variation_sku"]
)

df_Items["skuCount"] = df_Items.groupby("sku")["sku"].transform("count")

df_Items.head()

# %%
queryBrandMapping = """
SELECT 
    eid.item_id,
    b.name AS BrandName
FROM `ozitech.prod_ozi_products.ecommerce_item_details` eid
LEFT JOIN `ozitech.prod_ozi_products.brands` b
    ON eid.brand_id = b.id ;
"""

df_BrandMapping = client_bq.query(
    queryBrandMapping,
    location="asia-south1"
).to_dataframe()

df_BrandMapping = df_BrandMapping[["item_id", "BrandName"]]
df_BrandMapping.drop_duplicates(subset=["item_id"], inplace=True)

df_BrandMapping_vA = pd.merge(df_Items, df_BrandMapping, left_on="id", right_on="item_id", how="left")
df_BrandMapping_vA = df_BrandMapping_vA[["id", "category_id", "sku", "try_and_buy","is_returnable","variation_sku","sku_RL","BrandName"]]

cat_parent_map = df_CategoriesData.set_index("category_id")["parent_id"]
cat_name_map = df_CategoriesData.set_index("category_id")["display_name"]
df_BrandMapping_vA["ParentCatID"] = np.where(
    df_BrandMapping_vA["category_id"].isna(),
    "",
    df_BrandMapping_vA["category_id"].map(cat_parent_map).fillna("-")
)

df_BrandMapping_vA["TopParentCatID"] = np.where(
    df_BrandMapping_vA["category_id"].isna(),
    "",
    df_BrandMapping_vA["ParentCatID"].map(cat_parent_map).fillna("-")
)

df_BrandMapping_vA["ParentCatName"] = np.where(
    df_BrandMapping_vA["category_id"].isna(),
    "More",
    df_BrandMapping_vA["category_id"].map(cat_name_map).fillna("More")
)

df_BrandMapping_vA["TopParentCatName"] = np.where(
    df_BrandMapping_vA["category_id"].isna(),
    "More",
    df_BrandMapping_vA["ParentCatID"].map(cat_name_map).fillna("More")
)

df_BrandMapping_vA["CatName_A"] = np.select(
    [
        df_BrandMapping_vA["ParentCatID"] == 27,
        df_BrandMapping_vA["ParentCatID"] == 22
    ],
    [
        "Formula",
        "Diaper"
    ],
    default=df_BrandMapping_vA["TopParentCatName"]
)

df_BrandMapping_vA = df_BrandMapping_vA [["id","category_id","sku","try_and_buy","is_returnable","variation_sku","sku_RL","BrandName","ParentCatID","TopParentCatID","ParentCatName","TopParentCatName","CatName_A"]]

df_BrandMapping_vA.to_csv('queryItems_ProductMetricsReportNewBVN.csv',index = False)
df_BrandMapping_vA

# %%
queryOrdersFirst = """
SELECT
    user_id,
    id AS first_order_id,
    FOrDT_created_at AS FirstOrderDateTime
FROM (
    SELECT
        o.user_id,
        o.id,

        CASE
            WHEN o.scheduled > 0 THEN o.schedule_at
            ELSE o.created_at
        END AS FOrDT_created_at,

        ROW_NUMBER() OVER (
            PARTITION BY o.user_id
            ORDER BY o.created_at ASC
        ) AS rn

    FROM `ozitech.prod_ozi_products.orders` o

    /* 🔑 Deduplicate order_stores with delivered priority */
    LEFT JOIN (
        SELECT *
        FROM (
            SELECT
                os.*,
                ROW_NUMBER() OVER (
                    PARTITION BY os.order_id
                    ORDER BY
                        (os.order_status = 'delivered') DESC,
                        os.updated_at DESC
                ) AS rn
            FROM `ozitech.prod_ozi_products.order_stores` os
        ) t
        WHERE rn = 1
    ) os
        ON o.id = os.order_id

    WHERE
        /* ✅ Priority logic */
        COALESCE(os.order_status, o.order_status) = 'delivered'
        AND (
            COALESCE(os.return_type, o.return_type) != 'complete'
            OR COALESCE(os.return_type, o.return_type) IS NULL
        )
        AND o.created_at >= '2025-08-01'
) final
WHERE rn = 1
"""

df_OrdersFirst = client_bq.query(
    queryOrdersFirst,
    location="asia-south1"
).to_dataframe()

df_OrdersFirst

# %%
df_OrdersFirst["FirstOrderDate"] = df_OrdersFirst["FirstOrderDateTime"].dt.date
df_OrdersFirst.sort_values(by=["user_id", "FirstOrderDateTime"], ascending=[True, True], inplace=True)
df_OrdersFirst = df_OrdersFirst[["user_id", "first_order_id", "FirstOrderDateTime", "FirstOrderDate"]]
df_OrdersFirst.to_csv('dailyProduct_queryOrdersFirstFlagNewBVN.csv',index = False)
df_OrdersFirst
df_OrdersFirst = df_OrdersFirst.drop_duplicates(subset=["user_id"], keep="first")


# %%
queryOrders = """
SELECT
    o.*,

    /* ✅ migration-safe overrides */
    COALESCE(os.order_status, o.order_status) AS final_order_status,
    COALESCE(os.return_type, o.return_type) AS final_return_type,

    (CASE 
        WHEN o.scheduled > 0 THEN o.schedule_at 
        ELSE o.created_at 
     END) AS Final_DOD,

    /* delivery address fields */
    JSON_VALUE(o.delivery_address, '$.contact_person_name') AS contact_person_name,
    JSON_VALUE(o.delivery_address, '$.contact_person_number') AS contact_person_number,
    JSON_VALUE(o.delivery_address, '$.address_type') AS address_type,
    JSON_VALUE(o.delivery_address, '$.address') AS address,
    JSON_VALUE(o.delivery_address, '$.longitude') AS del_longitude,
    JSON_VALUE(o.delivery_address, '$.latitude') AS del_latitude

FROM `ozitech.prod_ozi_products.orders` o

LEFT JOIN `ozitech.prod_ozi_products.order_stores` os
    ON o.id = os.order_id

WHERE DATE(o.created_at) >= '2025-08-01'
"""
df_Orders = client_bq.query(
    queryOrders,
    location="asia-south1"
).to_dataframe()

df_Orders


# %%

# %%
df_Orders[df_Orders["id"]== 2007474]
# =================================================
# 1️⃣ Drop excluded order IDs
# =================================================
EXCLUDED_ORDER_IDS = [201666, 201680, 201706, 201711, 201715]
df_Orders = df_Orders.loc[~df_Orders["id"].isin(EXCLUDED_ORDER_IDS)].copy()

EXCLUDED_user_IDS = [114596, 3891]
df_Orders = df_Orders.loc[~df_Orders["user_id"].isin(EXCLUDED_user_IDS)].copy()

# =================================================
# 2️⃣ Date derivations
# =================================================
df_Orders["CreatedDate"] = df_Orders["created_at"].dt.date
df_Orders["ScheduledDate"] = df_Orders["schedule_at"].dt.date

df_Orders["Scheduled_CreatedDate"] = np.where(
    df_Orders["scheduled"] > 0,
    df_Orders["ScheduledDate"],
    df_Orders["CreatedDate"]
)

df_Orders["created_at"] = pd.to_datetime(df_Orders["created_at"])
df_Orders["schedule_at"] = pd.to_datetime(df_Orders["schedule_at"])
df_Orders["Scheduled_CreatedDatetime"] = np.where(
    df_Orders["scheduled"] > 0,
    df_Orders["schedule_at"],
    df_Orders["created_at"]
)

# =================================================
# 3️⃣ Coupon title cleanup
# =================================================
df_Orders["coupon_discount_title"] = (
    df_Orders["coupon_discount_title"]
    .replace("", np.nan)
    .fillna("NoCouponApplied")
)
# =================================================
# 4️⃣ Order status overrides
# =================================================
MARKETING_ORDER_IDS = [
    201228, 201230, 201491, 201584, 201585,
    201711, 201715, 201812, 201835, 201886, 201894
]

df_Orders.loc[
    df_Orders["id"].isin(MARKETING_ORDER_IDS),
    "final_order_status"
] = "MarketingSalesInventory"

df_Orders.loc[
    df_Orders["user_id"] == 3941,
    "final_order_status"
] = "MarketingSalesInventory"

df_Orders.loc[
    df_Orders["user_id"] == 38038,
    "order_status"
] = "QCtesting"
# =================================================
# 5️⃣ Promised duration → minutes
# =================================================
import re
def parse_duration_to_minutes(val):
    if pd.isna(val):
        return np.nan
    val = str(val).lower().strip()
    nums = list(map(int, re.findall(r"\d+", val)))
    if "hour" in val:
        return nums[0] * 60 + (nums[1] if len(nums) > 1 else 0)
    return nums[0] if nums else np.nan

df_Orders["promised_duration"] = (
    df_Orders["promised_duration"]
    .apply(parse_duration_to_minutes)
    .astype(float)
)
# =================================================
# 6️⃣ Time-based features
# =================================================
df_Orders["CreatedTime"] = df_Orders["Scheduled_CreatedDatetime"].dt.time
df_Orders["CreatedHour"] = df_Orders["Scheduled_CreatedDatetime"].dt.hour
df_Orders["CreatedMonth"] = df_Orders["Scheduled_CreatedDatetime"].dt.month

# priority mapping
priority_map = {
    "delivered": 1,
    "reached_delivery": 2,
    "undelivered": 3,
    "rto_delivered": 4,
    "canceled": 5,
    "cancelled": 5,
    "rto_undelivered": 6,
    "confirmed": 7,
    "failed": 8,
    "pending": 9
}

# normalize
df_Orders["final_order_status"] = df_Orders["final_order_status"].str.lower()

# map priority (unknown → NaN)
priority = df_Orders["final_order_status"].map(priority_map)

# fallback: unknown statuses get lowest priority (so they don't override known ones)
priority_filled = priority.fillna(999)

# find best index per id
best_idx = priority_filled.groupby(df_Orders["id"]).idxmin()

# map best status back
best_status_map = df_Orders.loc[best_idx].set_index("id")["final_order_status"]

# update ONLY status column
df_Orders["final_order_status"] = df_Orders["id"].map(best_status_map)
# =================================================
# 7️⃣ Append return type to order status (SAFE)
# =================================================

delivered_mask = (
    (df_Orders["final_order_status"] == "delivered") &
    (
        (df_Orders["final_return_type"] != "complete") |
        (df_Orders["final_return_type"].isna())
    )
)

import numpy as np

# Step 1: group conditions
id_count = df_Orders.groupby("id")["id"].transform("count")

# ANY non-complete in that id
has_non_complete = (
    df_Orders["final_return_type"].ne("complete")
    .groupby(df_Orders["id"])
    .transform("any")
)

# Step 2: override mask (ONLY for delivered rows)
override_mask = (
    (id_count > 1) &
    (has_non_complete) &
    (df_Orders["final_order_status"] == "delivered")
)

# Step 3: preserve original
orig_status = df_Orders["final_order_status"]

# Step 4: apply logic
df_Orders["final_order_status"] = np.where(
    override_mask,
    "delivered",
    np.where(
        (orig_status == "delivered") &
        (
            (df_Orders["final_return_type"] != "complete") |
            (df_Orders["final_return_type"].isna())
        ),
        "delivered",
        np.where(
            (orig_status == "delivered") &
            (df_Orders["final_return_type"] == "complete"),
            orig_status + df_Orders["final_return_type"],
            orig_status
        )
    )
)

df_Orders.loc[delivered_mask, "Delivered_OrderCountByUser"] = (
    df_Orders.loc[delivered_mask]
    .groupby("user_id")["created_at"]
    .rank(method="first")
    .astype(int)
)

df_Orders.loc[delivered_mask, "TotalDelivered_OrderCountByUser"] = (
    df_Orders.loc[delivered_mask]
    .groupby("user_id")["created_at"]
    .transform("count")
)


# =================================================
# 9️⃣ Financial metrics
# =================================================
df_Orders["GrossValue"] = (
    df_Orders["order_amount"] +
    df_Orders["coupon_discount_amount"]
)

# Ensure numeric (handles Decimal from BigQuery)
for col in ["order_amount", "return_amount", "coupon_discount_amount"]:
    df_Orders[col] = pd.to_numeric(df_Orders[col], errors="coerce").fillna(0)

# Safe ratio (avoid 0/0 and inf)
ratio = np.where(
    df_Orders["order_amount"] == 0,
    0,
    df_Orders["return_amount"] / df_Orders["order_amount"]
)

# Final calculation
df_Orders["CouponDiscountToConsider"] = np.where(
    df_Orders["id"].isna() | (df_Orders["id"] == ""),
    np.nan,
    np.maximum((1 - ratio) * df_Orders["coupon_discount_amount"], 0)
)
df_Orders = df_Orders.drop_duplicates(subset=["id"], keep="first")


# =================================================
# 🔟 Final column selection
# =================================================
FINAL_COLUMNS = [
    "id", "user_id", "order_amount", "coupon_discount_amount",
    "return_amount", "coupon_discount_title", "final_order_status",
    "coupon_code", "created_at", "is_try_and_buy","scheduled",
    "Scheduled_CreatedDate", "CreatedTime", "CreatedHour",
    "CreatedMonth", "Delivered_OrderCountByUser",
    "CouponDiscountToConsider",
    "TotalDelivered_OrderCountByUser", "address","Final_DOD","contact_person_number"
]

df_Orders = (
    df_Orders[FINAL_COLUMNS]
    .rename(columns={"final_order_status": "order_status"})
)

df_Orders
import numpy as np

df_Orders = df_Orders.sort_values(['user_id','created_at'])

df_Orders['first_delivered_date'] = (
    df_Orders['created_at']
    .where(df_Orders['order_status']=='delivered')
    .groupby(df_Orders['user_id'])
    .transform('min')
)

df_Orders['OrderType'] = np.where(
    df_Orders['first_delivered_date'].isna(),
    'NewOrder',
    np.where(
        df_Orders['created_at'] <= df_Orders['first_delivered_date'],
        'NewOrder',
        'RepeatOrder'
    )
)

df_Orders.drop(columns=['first_delivered_date'], inplace=True)
df_Orders =df_Orders[["id", "user_id", "order_amount", "coupon_discount_amount",
    "return_amount", "coupon_discount_title", "order_status",
    "coupon_code", "created_at", "is_try_and_buy","scheduled",
    "Scheduled_CreatedDate", "CreatedTime", "CreatedHour",
    "CreatedMonth", "Delivered_OrderCountByUser",
    "CouponDiscountToConsider",
    "TotalDelivered_OrderCountByUser", "address","Final_DOD","OrderType","contact_person_number"]]
df_Orders.head()

# %%
import numpy as np
s = df_Orders["address"].str.lower()

df_Orders["AD2"] = np.select(
    [
        s.str.contains("dwarka express|dwarka expy", na=False),
        s.str.contains("gurgaon|gurugram", na=False),
        s.str.contains("dwarka", na=False),
        s.str.contains("noida", na=False)
    ],
    [
        "Gurgaon",
        "Gurgaon",
        "Dwarka",
        "Noida"
    ],
    default="Gurgaon"
)
df_Orders

# %%
import pandas as pd
import mysql.connector
import gspread
from oauth2client.service_account import ServiceAccountCredentials

# ==========================
# CONFIG
# ==========================
SHEET_ID = "1yXU4J5wRTCscjL06TG2nBnzc-fg-i3nVyAbwHBQCkMQ"
WORKSHEET_NAME = "User_Channel"
GOOGLE_CREDS_FILE = "/home/ubuntu/Manpreet/atomic-drake-6678c2060223.json"
# ==========================
# GOOGLE SHEET CONNECTION
# ==========================
scope = [
    "https://spreadsheets.google.com/feeds",
    "https://www.googleapis.com/auth/drive"
]

creds = ServiceAccountCredentials.from_json_keyfile_name(
    GOOGLE_CREDS_FILE, scope
)
client = gspread.authorize(creds)

sheet = client.open_by_key(SHEET_ID)
worksheet = sheet.worksheet(WORKSHEET_NAME)

df = pd.DataFrame(worksheet.get_all_records())
df = df[["Uid", "Venue"]].assign(Channel="OFFLINE")
df
# Step 1: Prepare mapping df
df_map = df[["Uid", "Venue"]].copy()
df_map["Channel"] = "OFFLINE"

# Step 2: Ensure datatype match
df_map["Uid"] = df_map["Uid"].astype(str)
df_Orders["user_id"] = df_Orders["user_id"].astype(str)

# Step 3: Merge
df_Orders = df_Orders.merge(
    df_map,
    left_on="user_id",
    right_on="Uid",
    how="left"
)
df_Orders

# %%

# Step 4: Fill missing Channel as ONLINE
df_Orders["Channel"] = df_Orders["Channel"].fillna("ONLINE")

# Step 5: Rename Venue → ChannelType
df_Orders.rename(columns={"Venue": "ChannelType"}, inplace=True)

df_Orders['Scheduled_CreatedDate'] = pd.to_datetime(
    df_Orders['Scheduled_CreatedDate'],
    errors='coerce'
).dt.date

df_Orders


# %%
# Step 7: Keep required columns
df_Orders = df_Orders [['id', 'user_id', 'order_amount', 'coupon_discount_amount',
       'return_amount', 'coupon_discount_title', 'order_status', 'coupon_code',
       'created_at', 'is_try_and_buy', 'scheduled', 'Scheduled_CreatedDate',
       'CreatedTime', 'CreatedHour', 'CreatedMonth',
       'Delivered_OrderCountByUser', 'CouponDiscountToConsider',
       'TotalDelivered_OrderCountByUser', 'address', 'Final_DOD', 'OrderType',
       'AD2','ChannelType', 'Channel',"contact_person_number"]]
df_Orders

# %%
# Create set of first order IDs (fast lookup)
first_orders_set = set(df_OrdersFirst["first_order_id"])

# Create column
df_Orders["NEW_REPEAT"] = np.where(
    df_Orders["id"].isin(first_orders_set),
    "NEW",
    "REPEAT"
) 

df_Orders

# %%
# Ensure numeric + handle nulls
df_Orders["GrossValue"] = (
    pd.to_numeric(df_Orders["order_amount"], errors="coerce").fillna(0) +
    pd.to_numeric(df_Orders["coupon_discount_amount"], errors="coerce").fillna(0)
)

df_Orders["NetValue"] = (
    pd.to_numeric(df_Orders["order_amount"], errors="coerce").fillna(0) -
    pd.to_numeric(df_Orders["return_amount"], errors="coerce").fillna(0)
)
df_Orders

# %%
# Step 1: Clean keys (VERY IMPORTANT)
df_Orders["user_id"] = df_Orders["user_id"].astype(str).str.strip()
df_OrdersFirst["user_id"] = df_OrdersFirst["user_id"].astype(str).str.strip()

# Step 2: Remove duplicates (important for map)
df_OrdersFirst = df_OrdersFirst.drop_duplicates(subset=["user_id"])

# Step 3: Create mapping
first_order_map = df_OrdersFirst.set_index("user_id")["FirstOrderDateTime"]

# Step 4: Map
df_Orders["FirstOrderDateTime"] = df_Orders["user_id"].map(first_order_map)

# Step 5: Fill missing
df_Orders["FirstOrderDateTime"] = df_Orders["FirstOrderDateTime"].fillna("-")
df_Orders

# %%
df_Orders["Scheduled_CreatedDate"] = pd.to_datetime(
    df_Orders["Scheduled_CreatedDate"], errors="coerce"
)
df_Orders["order_month"] = df_Orders["Scheduled_CreatedDate"].dt.to_period("M")
counts = (
    df_Orders[df_Orders["order_status"] == "delivered"]
    .groupby(["user_id", "order_month"])
    .size()
    .reset_index(name="order_count")
)

df_Orders = df_Orders.merge(
    counts,
    on=["user_id", "order_month"],
    how="left"
)

df_Orders["Ordered in Acq Month"] = np.where(
    df_Orders["order_count"] > 1,
    1,
    0
)
df_Orders

# %%
df_Orders = df_Orders.drop(columns=["order_month", "order_count"])
df_Orders

# %%
# Convert to datetime (invalid → NaT)
df_Orders["FirstOrderDateTime"] = pd.to_datetime(
    df_Orders["FirstOrderDateTime"], errors="coerce"
)

# Create Cohort Month (1st day of month)
df_Orders["CohortMonth_Calc"] = df_Orders["FirstOrderDateTime"].dt.to_period("M").dt.to_timestamp()

# Replace NaT with blank (like sheet "-")
df_Orders["CohortMonth_Calc"] = df_Orders["CohortMonth_Calc"].fillna("")
df_Orders

# %%
df_Orders["MonthlyCohort_Index"] = np.where(
    df_Orders["CohortMonth_Calc"].notna(),
    (df_Orders["Scheduled_CreatedDate"].dt.year - df_Orders["CohortMonth_Calc"].dt.year) * 12 +
    (df_Orders["Scheduled_CreatedDate"].dt.month - df_Orders["CohortMonth_Calc"].dt.month) + 1,
    ""
)
df_Orders

# %%

# %%
df_Orders[df_Orders["id"] == 118923]
df_Orders.columns


# %%
df_Orders = df_Orders [["id","user_id","order_amount","coupon_discount_amount",
"return_amount","coupon_discount_title","order_status","coupon_code","created_at",
"is_try_and_buy","scheduled","Scheduled_CreatedDate","CreatedTime","CreatedHour","CreatedMonth",
"Delivered_OrderCountByUser","CouponDiscountToConsider","TotalDelivered_OrderCountByUser",
"address","Final_DOD","OrderType",
"AD2","contact_person_number","Channel","NEW_REPEAT","GrossValue",
"NetValue","FirstOrderDateTime","Ordered in Acq Month","CohortMonth_Calc","MonthlyCohort_Index",
"ChannelType"]]

df_Orders2=df_Orders[["id","user_id","order_amount","coupon_discount_amount",
                      "return_amount","order_status","Scheduled_CreatedDate",
                      "CreatedTime","CreatedHour","Delivered_OrderCountByUser",
                      "CouponDiscountToConsider","TotalDelivered_OrderCountByUser",
                      "OrderType","AD2","Channel","Ordered in Acq Month","CohortMonth_Calc",
                      "MonthlyCohort_Index","ChannelType"]]
df_Orders2.to_csv('OrdersNewBVN.csv', index=False)

df_Orders2


# %%
id_counts = df_Orders["id"].value_counts()
duplicate_ids = id_counts[id_counts > 1].index

df_Orders[df_Orders["id"].isin(duplicate_ids)]
df_Orders[df_Orders["id"].isin(duplicate_ids)].sort_values("id")


# %%

uniOrderIDs = tuple(df_Orders["id"].astype(str).unique())
placeholders_uniOrderIDs = ', '.join(['%s'] * len(uniOrderIDs))


# %%
ordersDetails_query = """
SELECT
    id,
    item_id,
    order_id,
    price,
    discount_on_item,
    quantity,

    JSON_VALUE(item_details, '$.name') AS item_name,

    COALESCE(
        -- ✅ FIX: CAST to STRING
        NULLIF(NULLIF(NULLIF(LOWER(CAST(sku_id AS STRING)), 'null'), ''), '[]'),

        NULLIF(NULLIF(NULLIF(
            LOWER(JSON_VALUE(variation, '$[0].sku')),
        'null'), ''), '[]'),

        NULLIF(NULLIF(NULLIF(
            LOWER(JSON_VALUE(item_details, '$.sku')),
        'null'), ''), '[]'),

        'NA'
    ) AS item_sku,

    JSON_VALUE(item_details, '$.is_rx') AS is_rx,

    is_return,
    return_item_date,
    is_gift,

    IFNULL(store_id, 11) AS store_id

FROM `ozitech.prod_ozi_products.order_details`
WHERE order_id IN UNNEST(@order_ids)
"""
from google.cloud import bigquery

job_config = bigquery.QueryJobConfig(
    query_parameters=[
        bigquery.ArrayQueryParameter("order_ids", "INT64", uniOrderIDs)
    ]
)

df_ordersDetailsData = client_bq.query(
    ordersDetails_query,
    job_config=job_config,
    location="asia-south1"
).to_dataframe()
# df_ordersDetailsData["item_sku"] = np.where(df_ordersDetailsData["item_sku"].isnull() | (df_ordersDetailsData["item_sku"] == "") | (df_ordersDetailsData["item_sku"] == "null"), df_ordersDetailsData["item__sku"], df_ordersDetailsData["item_sku"])
# df_ordersDetailsData["item_sku"] = df_ordersDetailsData["item__sku"]
cols = ["price", "discount_on_item", "quantity", "is_gift"]

for col in cols:
    df_ordersDetailsData[col] = pd.to_numeric(
        df_ordersDetailsData[col],
        errors="coerce"
    ).fillna(0)
df_ordersDetailsData['SellingPriceX_Quantity'] = ((df_ordersDetailsData['price'].fillna(0) - df_ordersDetailsData['discount_on_item'].fillna(0)) * df_ordersDetailsData['quantity'].fillna(0)).round(2)
df_ordersDetailsData['isGift_Price'] = (df_ordersDetailsData['quantity'].fillna(0) * df_ordersDetailsData['is_gift'].fillna(0) * 10).round(2)

df_ordersDetailsData["GrossValue"] = (df_ordersDetailsData['SellingPriceX_Quantity'].fillna(0) + df_ordersDetailsData['isGift_Price'].fillna(0)).round(2)
order_sum = (
    df_ordersDetailsData
    .groupby('order_id')['SellingPriceX_Quantity']
    .transform('sum')
)

df_ordersDetailsData['Percent_Contribution'] = (
    df_ordersDetailsData['SellingPriceX_Quantity']
    .div(order_sum.where(order_sum != 0))
).fillna(0).round(6)


return_order_sum = (
    df_ordersDetailsData
    .where(df_ordersDetailsData['is_return'] == 1)
    .groupby('order_id')['SellingPriceX_Quantity']
    .transform('sum')
)

df_ordersDetailsData['Refund_Percentage'] = (
    df_ordersDetailsData['SellingPriceX_Quantity']
    .div(return_order_sum.where(return_order_sum != 0))
).where(df_ordersDetailsData['is_return'] == 1, 0)
df_ordersDetailsData['Refund_Percentage'] = (df_ordersDetailsData['Refund_Percentage'].round(6))


non_return_order_sum = (
    df_ordersDetailsData
    .where(df_ordersDetailsData['is_return'] == 0)
    .groupby('order_id')['SellingPriceX_Quantity']
    .transform('sum')
)

df_ordersDetailsData['Non_Refund_Percentage'] = (
    df_ordersDetailsData['SellingPriceX_Quantity']
    .div(non_return_order_sum.where(non_return_order_sum != 0))
).where(df_ordersDetailsData['is_return'] == 0, 0)
df_ordersDetailsData['Non_Refund_Percentage'] = (df_ordersDetailsData['Non_Refund_Percentage'].round(6))
df_ordersDetailsData

df_ordersDetailsData = df_ordersDetailsData[["id", "order_id", "item_name","item_id","price", "discount_on_item", "quantity", "item_sku", "is_return", "is_gift", "is_rx", "SellingPriceX_Quantity", "isGift_Price", "GrossValue", "Percent_Contribution", "Refund_Percentage", "Non_Refund_Percentage","store_id"]]
df_ordersDetailsData


# %%
df_ordersDetailsData = df_ordersDetailsData.merge(
    df_Orders[
        [
            "id",
            "user_id",
            "AD2",
            "is_try_and_buy",
            "coupon_code",
            "order_status",
            "Scheduled_CreatedDate",
            "NEW_REPEAT",
            "Delivered_OrderCountByUser",
            "Channel"
        ]
    ],
    left_on="order_id",
    right_on="id",
    how="left"
)

df_ordersDetailsData

# %%
if "id_x" in df_ordersDetailsData.columns:
    df_ordersDetailsData.rename(columns={"id_x": "id"}, inplace=True)

# %%
import numpy as np

# =========================================
# STEP 1: CLEAN & DATATYPE ALIGNMENT
# =========================================

df_BrandMapping_vA["sku"] = df_BrandMapping_vA["sku"].astype(str).str.strip()
df_BrandMapping_vA["id"] = df_BrandMapping_vA["id"].astype(str).str.strip()

df_ordersDetailsData["item_sku"] = df_ordersDetailsData["item_sku"].astype(str).str.strip()
df_ordersDetailsData["item_id"] = df_ordersDetailsData["item_id"].astype(str).str.strip()

# =========================================
# STEP 2: DEDUPLICATION
# =========================================

sku_df = (
    df_BrandMapping_vA
    .sort_values("id")
    .drop_duplicates(subset=["sku"], keep="first")
)

id_df = (
    df_BrandMapping_vA
    .sort_values("id")
    .drop_duplicates(subset=["id"], keep="first")
)

# =========================================
# STEP 3: CREATE LOOKUP MAPS
# =========================================

# SKU maps
sku_to_brand = sku_df.set_index("sku")["BrandName"]
sku_to_cat = sku_df.set_index("sku")["CatName_A"]
sku_to_parent = sku_df.set_index("sku")["ParentCatName"]
sku_to_top_parent = sku_df.set_index("sku")["TopParentCatName"]
sku_to_parent_sku = sku_df.set_index("sku")["sku_RL"]
sku_to_tnb = sku_df.set_index("sku")["try_and_buy"]

# ID maps
id_to_brand = id_df.set_index("id")["BrandName"]
id_to_cat = id_df.set_index("id")["CatName_A"]
id_to_parent = id_df.set_index("id")["ParentCatName"]
id_to_top_parent = id_df.set_index("id")["TopParentCatName"]
id_to_tnb = id_df.set_index("id")["try_and_buy"]
id_to_parent_sku = id_df.set_index("id")["sku_RL"]

# =========================================
# STEP 4: BRAND
# =========================================

brand_from_sku = df_ordersDetailsData["item_sku"].map(sku_to_brand).replace("More", np.nan)

df_ordersDetailsData["Brand"] = (
    brand_from_sku
    .combine_first(df_ordersDetailsData["item_id"].map(id_to_brand))
    .fillna("-")
)

# =========================================
# STEP 5: CAT NAME
# =========================================

cat_from_sku = df_ordersDetailsData["item_sku"].map(sku_to_cat).replace("More", np.nan)

df_ordersDetailsData["CatName"] = (
    cat_from_sku
    .combine_first(df_ordersDetailsData["item_id"].map(id_to_cat))
    .fillna("More")
)

# =========================================
# STEP 6: PARENT CAT NAME
# =========================================

parent_from_sku = df_ordersDetailsData["item_sku"].map(sku_to_parent).replace("More", np.nan)

df_ordersDetailsData["ParentCatName"] = (
    parent_from_sku
    .combine_first(df_ordersDetailsData["item_id"].map(id_to_parent))
    .fillna("More")
)

# =========================================
# STEP 7: TOP PARENT CAT NAME
# =========================================

top_parent_from_sku = df_ordersDetailsData["item_sku"].map(sku_to_top_parent).replace("More", np.nan)

df_ordersDetailsData["TopParentCatName"] = (
    top_parent_from_sku
    .combine_first(df_ordersDetailsData["item_id"].map(id_to_top_parent))
    .fillna("More")
)

# =========================================
# STEP 8: PARENT SKU
# =========================================

parent_sku_from_sku = df_ordersDetailsData["item_sku"].map(sku_to_parent_sku).replace("More", np.nan)

df_ordersDetailsData["ParentSKU"] = (
    parent_sku_from_sku
    .combine_first(df_ordersDetailsData["item_id"].map(id_to_parent_sku))
    .fillna("More")
)

# =========================================
# STEP 9: TRY & BUY PRODUCT
# =========================================

tnb_from_sku = df_ordersDetailsData["item_sku"].map(sku_to_tnb)

df_ordersDetailsData["TnB_Product"] = (
    tnb_from_sku
    .combine_first(df_ordersDetailsData["item_id"].map(id_to_tnb))
    .astype("object")   # 👈 IMPORTANT FIX
    .fillna("-")
)
# =========================================
# STEP 10: HANDLE BLANK SKU
# =========================================

mask_blank = (
    df_ordersDetailsData["item_sku"].isna() |
    (df_ordersDetailsData["item_sku"] == "") |
    (df_ordersDetailsData["item_sku"] == "nan")
)

cols = [
    "Brand",
    "CatName",
    "ParentCatName",
    "TopParentCatName",
    "ParentSKU",
    "TnB_Product"
]

for col in cols:
    df_ordersDetailsData.loc[mask_blank, col] = ""

# =========================================
# DONE ✅
# =========================================

df_ordersDetailsData


df_ordersDetailsData[df_ordersDetailsData["order_id"] == 200089]
df_ordersDetailsData.columns

df_ordersDetailsData['Scheduled_CreatedDate'] = pd.to_datetime(
    df_ordersDetailsData['Scheduled_CreatedDate'],
    format='mixed',     # key for mixed formats
    dayfirst=True,
    errors='raise'      # IMPORTANT: no silent failure
).dt.date

df_ordersDetailsData2 = df_ordersDetailsData[["id", "order_id", "item_name","item_id","price",
 "discount_on_item", "quantity", "item_sku", "is_return", "is_gift", "is_rx", 
 "SellingPriceX_Quantity", "isGift_Price", "GrossValue", "Percent_Contribution", 
 "Refund_Percentage", "Non_Refund_Percentage","store_id",'Brand','user_id',
 'Delivered_OrderCountByUser','NEW_REPEAT','CatName','ParentCatName', 'TopParentCatName',
 'Scheduled_CreatedDate','order_status','ParentSKU','Channel','TnB_Product', 'coupon_code',
 "is_try_and_buy"
 ]]
df_ordersDetailsData2 = df_ordersDetailsData[["id", "order_id", "item_name","item_id","price",
 "discount_on_item", "quantity", "item_sku", "is_return", "is_gift", 
 "SellingPriceX_Quantity", "GrossValue", "Percent_Contribution","Non_Refund_Percentage","store_id",'Brand','user_id',
 'Delivered_OrderCountByUser','NEW_REPEAT','CatName','ParentCatName', 'TopParentCatName',
 'Scheduled_CreatedDate','order_status','ParentSKU','Channel','TnB_Product', 'coupon_code',
 "is_try_and_buy"
 ]]




# %%
df_ordersDetailsData2["Coupon_Amount_After_Return"] = np.where(
    df_ordersDetailsData2["is_return"] != 0,
    0,
    df_ordersDetailsData2["order_id"]
        .map(df_Orders2.set_index("id")["CouponDiscountToConsider"])
        .fillna(0)
        * df_ordersDetailsData2["Non_Refund_Percentage"]
)


# %%

df_ordersDetailsData2[df_ordersDetailsData2["order_id"] == 2058255]


# %%
import pandas as pd
import numpy as np
import gspread
from oauth2client.service_account import ServiceAccountCredentials

# =========================================
# 1️⃣ READ COGS SHEET
# =========================================
scope = [
    "https://spreadsheets.google.com/feeds",
    "https://www.googleapis.com/auth/drive"
]

creds = ServiceAccountCredentials.from_json_keyfile_name(
    "/home/ubuntu/Aman/Aman.json",   # 🔁 replace
    scope
)

client = gspread.authorize(creds)

sheet = client.open_by_key("1BCJUM1G3Wq9h_QdU1wWb15KnXL_0pESibzeLwXFctcs")
ws = sheet.worksheet("COGS_ecom")

df_cogs = pd.DataFrame(ws.get_all_records())

# =========================================
# 2️⃣ CLEAN COGS DATA
# =========================================
df_cogs = df_cogs[["sku", "wtd_avg"]].copy()

df_cogs["sku"] = df_cogs["sku"].astype(str).str.strip()
df_cogs["wtd_avg"] = pd.to_numeric(df_cogs["wtd_avg"], errors="coerce")

# drop null sku
df_cogs = df_cogs[df_cogs["sku"] != ""]

# drop duplicates (important for map safety)
df_cogs = df_cogs.drop_duplicates(subset=["sku"], keep="first")

# =========================================
# 3️⃣ PREPARE ORDER DATA
# =========================================
df_ordersDetailsData2["item_sku"] = (
    df_ordersDetailsData2["item_sku"]
    .astype(str)
    .str.strip()
)

df_ordersDetailsData2["quantity"] = pd.to_numeric(
    df_ordersDetailsData2["quantity"], errors="coerce"
).fillna(0)

df_ordersDetailsData2["is_return"] = pd.to_numeric(
    df_ordersDetailsData2["is_return"], errors="coerce"
).fillna(0)

# =========================================
# 4️⃣ CREATE LOOKUP MAP (SAFE)
# =========================================
cogs_map = df_cogs.set_index("sku")["wtd_avg"]

# map once (fast)
mapped_cogs = df_ordersDetailsData2["item_sku"].map(cogs_map)

# =========================================
# 5️⃣ APPLY FINAL LOGIC
# =========================================
df_ordersDetailsData2["COGSxQuantity"] = np.where(
    df_ordersDetailsData2["item_sku"] == "",
    np.nan,   # blank SKU → blank

    np.where(
        df_ordersDetailsData2["is_return"] == 1,
        0,   # returned → 0

        np.where(
            mapped_cogs.isna(),
            np.nan,   # not found in COGS → blank
            mapped_cogs * df_ordersDetailsData2["quantity"]
        )
    )
)
df_ordersDetailsData2


# %%
df_ordersDetailsData2[df_ordersDetailsData2["order_id"] == 124325]


# %%
import pandas as pd
import numpy as np

# =========================================
# 1️⃣ CLEAN KEYS (VERY IMPORTANT)
# =========================================
df_ordersDetailsData2["order_id"] = (
    df_ordersDetailsData2["order_id"].astype(str).str.strip()
)

df_Orders2["id"] = (
    df_Orders2["id"].astype(str).str.strip()
)

# =========================================
# 2️⃣ ENSURE NUMERIC COLUMNS
# =========================================
df_ordersDetailsData2["Percent_Contribution"] = pd.to_numeric(
    df_ordersDetailsData2["Percent_Contribution"], errors="coerce"
).fillna(0)

df_Orders2["coupon_discount_amount"] = pd.to_numeric(
    df_Orders2["coupon_discount_amount"], errors="coerce"
).fillna(0)

# =========================================
# 3️⃣ DEDUP ORDERS (IMPORTANT FOR MAP)
# =========================================
df_Orders2 = df_Orders2.drop_duplicates(subset=["id"], keep="first")

# =========================================
# 4️⃣ CREATE LOOKUP MAP
# =========================================
coupon_map = df_Orders2.set_index("id")["coupon_discount_amount"]

# =========================================
# 5️⃣ APPLY LOGIC
# =========================================
df_ordersDetailsData2["Coupon_Discount_While_Ordering"] = (
    df_ordersDetailsData2["order_id"]
        .map(coupon_map)
        .fillna(0)
        * df_ordersDetailsData2["Percent_Contribution"]
)


# %%
df_ordersDetailsData2[df_ordersDetailsData2["order_id"] == "115153"]


# %%
import numpy as np
import pandas as pd

# =========================================
# 1️⃣ ENSURE NUMERIC TYPES (VERY IMPORTANT)
# =========================================
num_cols = [
    "GrossValue",
    "Coupon_Discount_While_Ordering",
    "COGSxQuantity",
    "is_return"
]

for col in num_cols:
    df_ordersDetailsData2[col] = pd.to_numeric(
        df_ordersDetailsData2[col], errors="coerce"
    ).fillna(0)

# =========================================
# 2️⃣ ORDER AMOUNT AFTER DISCOUNT
# =========================================
df_ordersDetailsData2["OrderAmount_After_Discount"] = (
    df_ordersDetailsData2["GrossValue"]
    - df_ordersDetailsData2["Coupon_Discount_While_Ordering"]
)

# =========================================
# 3️⃣ RETURN AMOUNT
# =========================================
df_ordersDetailsData2["Return_Amount"] = np.where(
    df_ordersDetailsData2["is_return"] == 1,
    df_ordersDetailsData2["OrderAmount_After_Discount"],
    0
)

# =========================================
# 4️⃣ NET REVENUE
# =========================================
df_ordersDetailsData2["Net_Revenue"] = (
    df_ordersDetailsData2["OrderAmount_After_Discount"]
    - df_ordersDetailsData2["Return_Amount"]
)

# =========================================
# 5️⃣ GROSS MARGIN
# =========================================
df_ordersDetailsData2["Gross_Margin"] = np.where(
    df_ordersDetailsData2["is_return"] == 1,
    0,
    df_ordersDetailsData2["GrossValue"]
    - df_ordersDetailsData2["COGSxQuantity"]
)

# =========================================
# 6️⃣ NET MARGIN
# =========================================
df_ordersDetailsData2["Net_Margin"] = np.where(
    df_ordersDetailsData2["is_return"] == 1,
    0,
    df_ordersDetailsData2["GrossValue"]
    - df_ordersDetailsData2["COGSxQuantity"]
    - df_ordersDetailsData2["Coupon_Discount_While_Ordering"]
)

# %%
df_ordersDetailsData2[df_ordersDetailsData2["order_id"] == "200929"]

# %%
df_Orders2["NetRevenue"] = (
    df_Orders2["id"].astype(str)
    .map(
        df_ordersDetailsData2
        .assign(order_id=lambda x: x["order_id"].astype(str))
        .groupby("order_id")["Net_Revenue"]
        .sum()
    )
    .fillna(0)
)

# %%
df_ordersDetailsData2["order_id"] = df_ordersDetailsData2["order_id"].astype(str)
df_ordersDetailsData2["store_id"] = df_ordersDetailsData2["store_id"].astype(str)

df_Orders2["id"] = df_Orders2["id"].astype(str)

store_map = (
    df_ordersDetailsData2
    .dropna(subset=["store_id"])
    .groupby("order_id")["store_id"]
    .agg(lambda x: ",".join(sorted(set(x))))
)

df_Orders2["Store_ID"] = df_Orders2["id"].map(store_map).fillna("")

# %%
df_Orders2["Final_City"] = np.where(
    df_Orders2["Store_ID"].str.contains(r"\b19\b", na=False),
    "Noida",
    df_Orders2["AD2"]
)

df_Orders2

# %%
df_Orders2[df_Orders2["id"] == "2050150"]

# %%
# =========================================
# 1️⃣ CLEAN KEYS (IMPORTANT)
# =========================================
df_ordersDetailsData2["order_id"] = df_ordersDetailsData2["order_id"].astype(str).str.strip()
df_Orders2["id"] = df_Orders2["id"].astype(str).str.strip()

# =========================================
# 2️⃣ CREATE LOOKUP MAP
# =========================================
city_map = df_Orders2.set_index("id")["Final_City"]

# =========================================
# 3️⃣ APPLY LOOKUP
# =========================================
df_ordersDetailsData2["Final_City"] = (
    df_ordersDetailsData2["order_id"]
    .map(city_map)
    .fillna("")
)



# %%
df_ordersDetailsData2[df_ordersDetailsData2["order_id"] == "2010851"]

# %%
df_ordersDetailsData2.columns

# %%
df_Orders2.columns

df_Orders2 = df_Orders2[['id', 'user_id', 'order_amount', 'coupon_discount_amount',
       'return_amount', 'order_status', 'Scheduled_CreatedDate', 'CreatedTime',
       'CreatedHour', 'Delivered_OrderCountByUser', 'CouponDiscountToConsider',
       'TotalDelivered_OrderCountByUser', 'OrderType',  'Channel',
       'Ordered in Acq Month', 'CohortMonth_Calc', 'MonthlyCohort_Index',
       'ChannelType', 'NetRevenue', 'Store_ID','Final_City']] 
df_Orders2

df_ordersDetailsData2 = df_ordersDetailsData2[['id', 'order_id', 'item_name', 'item_id', 'price', 'discount_on_item',
       'quantity', 'item_sku', 'is_return', 'is_gift',
       'SellingPriceX_Quantity', 'GrossValue', 'Percent_Contribution',
       'Non_Refund_Percentage', 'store_id', 'Brand', 'user_id',
       'Delivered_OrderCountByUser', 'NEW_REPEAT', 'CatName', 'ParentCatName',
       'TopParentCatName', 'Scheduled_CreatedDate', 'order_status',
       'ParentSKU', 'Channel', 'TnB_Product', 'coupon_code', 'is_try_and_buy',
       'Coupon_Amount_After_Return', 'COGSxQuantity',
       'Coupon_Discount_While_Ordering', 'OrderAmount_After_Discount',
       'Return_Amount', 'Net_Revenue', 'Gross_Margin', 'Net_Margin',
       'Final_City']]
df_ordersDetailsData2

df_Orders2

# %%
import pandas as pd
import numpy as np
from google.cloud import bigquery

# =========================================
# COMMON CLEAN FUNCTION
# =========================================
def clean_dataframe(df, id_cols, str_cols, num_cols, flag_cols=None, date_cols=None):
    df = df.copy()

    # remove bad values
    df.replace("-", None, inplace=True)

    # IDs → string
    for col in id_cols:
        df[col] = df[col].astype(str)

    # strings
    for col in str_cols:
        df[col] = df[col].astype(str)

    # numeric
    for col in num_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    # flags
    if flag_cols:
        for col in flag_cols:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0).astype("int64")

    # dates
    if date_cols:
        for col in date_cols:
            df[col] = pd.to_datetime(df[col], errors="coerce").dt.date

    # final null fix
    df = df.replace({np.nan: None})

    return df

# %%
# fix CreatedTime (IMPORTANT FIX)
df_Orders2["CreatedTime"] = df_Orders2["CreatedTime"].astype(str)
df_Orders2 = clean_dataframe(
    df_Orders2,
    id_cols=["id","user_id","Store_ID"],
    str_cols=["order_status","OrderType","Channel","ChannelType","Final_City","CreatedTime"],
    num_cols=[
        "order_amount","coupon_discount_amount","return_amount",
        "CouponDiscountToConsider","NetRevenue"
    ],
    flag_cols=None,
    date_cols=["Scheduled_CreatedDate","CohortMonth_Calc"]
)
df_Orders2


# %%
df_ordersDetailsData2 = clean_dataframe(
    df_ordersDetailsData2,
    id_cols=["id","order_id","item_id","item_sku","user_id","store_id"],
    str_cols=[
        "item_name","Brand","NEW_REPEAT","CatName",
        "ParentCatName","TopParentCatName",
        "order_status","ParentSKU","Channel",
        "TnB_Product","coupon_code","Final_City"
    ],
    num_cols=[
        "price","discount_on_item","quantity",
        "SellingPriceX_Quantity","GrossValue",
        "Percent_Contribution","Non_Refund_Percentage",
        "Coupon_Amount_After_Return","COGSxQuantity",
        "Coupon_Discount_While_Ordering",
        "OrderAmount_After_Discount","Return_Amount",
        "Net_Revenue","Gross_Margin","Net_Margin"
    ],
    flag_cols=["is_return","is_gift","is_try_and_buy"],
    date_cols=["Scheduled_CreatedDate"]
)

# %%
# ORDERS
client_bq.load_table_from_dataframe(
    df_Orders2,
    "ozitech.Analytics_DB.Analytics_orders",
    job_config=bigquery.LoadJobConfig(write_disposition="WRITE_TRUNCATE")
).result()

print("✅ Analytics_orders created")

# ORDER DETAILS
client_bq.load_table_from_dataframe(
    df_ordersDetailsData2,
    "ozitech.Analytics_DB.Analytics_order_details",
    job_config=bigquery.LoadJobConfig(write_disposition="WRITE_TRUNCATE")
).result()

print("✅ Analytics_order_details created")


