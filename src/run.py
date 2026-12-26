"""Clean the data, answer the 12 questions, export the dashboard file."""
import os, re, duckdb
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def load():
    con = duckdb.connect()
    con.execute(open("sql/01_clean.sql").read())
    return con

def questions(con):
    parts = re.split(r"^-- (Q\d+)\n", open("sql/02_questions.sql").read(), flags=re.M)[1:]
    return {q: (sql.strip(), con.sql(sql.strip().rstrip(";")).df()) for q, sql in zip(parts[::2], parts[1::2])}

def figures(con):
    """First row of every labelled query in sql/03_report_checks.sql."""
    parts = re.split(r"^-- (\w+)\n", open("sql/03_report_checks.sql").read(), flags=re.M)[1:]
    return {name: con.sql(q.strip().rstrip(";")).fetchall()[0] for name, q in zip(parts[::2], parts[1::2])}

if __name__ == "__main__":
    con = load()
    os.makedirs("results", exist_ok=True); os.makedirs("app_data", exist_ok=True)
    out = ["# Answer table\n"]
    for q, (sql, df) in questions(con).items():
        table = "| " + " | ".join(df.columns) + " |\n|" + "---|" * len(df.columns) + "\n"
        table += "".join("| " + " | ".join(map(str, r)) + " |\n" for r in df.astype(object).values)
        out.append(f"## {q}\n\n{table}\n```sql\n{sql}\n```\n")
        print(q, df.to_dict("records"))
    open("results/answers.md", "w", encoding="utf-8").write("\n".join(out))
    con.execute("""COPY (SELECT customer_id, store_id, city, ts, hour, night, since_launch, week, grp,
        gmv, discount, delivery_fee, refund, on_time, cm_variable, store_cost FROM orders ORDER BY ts)
        TO 'app_data/orders.parquet' (FORMAT parquet, COMPRESSION zstd)""")
