import logging
from datetime import datetime
import requests
import pandas as pd
from bs4 import BeautifulSoup
from io import StringIO
import csv
import sqlite3


def log_progress(message):
    timestamp = datetime.now().strftime('%Y-%m-%d-%H:%M:%S')
    with open("code_log.txt", "a") as f:
        f.write(f"{timestamp} : {message}\n")


def extract(url, table_attribs):
    html = requests.get(url, timeout=20).text
    soup = BeautifulSoup(html, "lxml")
    h = next((t for t in soup.find_all(['h1','h2','h3','h4','h5','h6'])
        if table_attribs.lower() in t.get_text(" ", strip=True).lower()), None)
    tbl = h.find_next("table")
    df = pd.read_html(StringIO(str(tbl)), flavor="lxml")[0]

    # Clean Market Cap column before renaming
    df["Market cap (US$ billion)"] = (
        df["Market cap (US$ billion)"]
        .astype(str)
        .str.strip()
        .str.replace(r"[^\d.\-]", "", regex=True)
        .astype(float)
    )

    df = df[["Bank name", "Market cap (US$ billion)"]].rename(
        columns={
            "Bank name": "Name",
            "Market cap (US$ billion)": "MC_USD_Billion"
        }
    )

    log_progress("Data extraction complete. Initiating Transformation process")
    return df


def transform(df, csv_path):
    exchange_rate_df = pd.read_csv(csv_path)
    rate_dict = exchange_rate_df.set_index("Currency").to_dict()["Rate"]

    df['MC_GBP_Billion'] = (df['MC_USD_Billion'] * rate_dict['GBP']).round(2)
    df['MC_EUR_Billion'] = (df['MC_USD_Billion'] * rate_dict['EUR']).round(2)
    df['MC_INR_Billion'] = (df['MC_USD_Billion'] * rate_dict['INR']).round(2)

    log_progress("Data transformation complete. Initiating Loading process")
    return df


def load_to_csv(df, output_path):
    df.to_csv(output_path, index=False)
    log_progress("Data saved to CSV file")


def load_to_db(df, sql_connection, table_name):
    df.to_sql(table_name, sql_connection, if_exists="replace", index=False)
    sql_connection.commit()
    log_progress("Data loaded to Database as a table, Executing queries")


def run_query(query_statement, sql_connection):
    cursor = sql_connection.cursor()
    cursor.execute(query_statement)
    rows = cursor.fetchall()

    # Print the query and its output
    print("\nQuery:", query_statement)
    for row in rows:
        print(row)
    log_progress("Process Complete")
    


if __name__ == "__main__":
    log_progress("Preliminaries complete. Initiating ETL process")

    url = "https://web.archive.org/web/20230908091635/https://en.wikipedia.org/wiki/List_of_largest_banks"
    table_attribs = "By market capitalization"
    csv_path = "https://cf-courses-data.s3.us.cloud-object-storage.appdomain.cloud/IBMSkillsNetwork-PY0221EN-Coursera/labs/v2/exchange_rate.csv"

    output_path = "/home/project/final_project/Largest_banks_data.csv"
    db_path = "Banks.db"
    table_name = "Largest_banks"

    df = extract(url, table_attribs)
    print(df)

    df = transform(df, csv_path)
    print(df)

    load_to_csv(df, output_path)
    log_progress("SQL Connection initiated")

    conn = sqlite3.connect(db_path)
    load_to_db(df, conn, table_name)

    run_query("SELECT * FROM Largest_banks", conn)
    run_query("SELECT AVG(MC_GBP_Billion) FROM Largest_banks", conn)
    run_query("SELECT Name from Largest_banks LIMIT 5", conn)
    
    conn.close()
    log_progress("Server Connection closed")
