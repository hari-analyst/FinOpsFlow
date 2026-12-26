# Mid-Review Notes: FinOpsFlow

## A. Slide deck (9 slides)

**Slide 1: Title.** FinOpsFlow: Cloud Cost Intelligence and Unit Economics Engine. Your name, internship, mentor, date.

**Slide 2: The problem.**
- Companies spend millions on AWS and Azure.
- Each provider's bill has different columns, formats and discount models.
- A bill says "we spent X". It cannot say "what does one premium user cost?"

**Slide 3: Architecture.** Draw the pipeline: AWS bill and Azure bill, then FOCUS normalization, then DuckDB, then dbt (staging, marts, tests), then dashboard. DAU data joins at the dbt step. (Screenshot of the dbt lineage graph if you made one.)

**Slide 4: Data and planted events.**
- Synthetic, seeded data: AWS 4.95M rows, Azure 4.95M rows, DAU 90 rows.
- Event 1: 15 Oct deployment, EC2 and VM cost +40%.
- Event 2: 5 to 7 Nov burst, one GPU machine.
- Why synthetic: real bills are confidential, and planted events let us prove detection later.

**Slide 5: FOCUS normalization (the main proof).**
- Table: three or four differences between AWS and Azure and how each was solved.
- Screenshot: docs/screenshots/normalization_audit.png (IDENTICAL schema line).
- Key idea: BilledCost vs EffectiveCost. Azure reservation: billed 0, effective [your number].

**Slide 6: DuckDB and the performance requirement.**
- focus_costs: 9,900,000 rows in one table.
- Required query (SUM(EffectiveCost) by month): [your time] seconds vs the 1 second limit. PASS.
- Screenshot: docs/screenshots/benchmark_result.png.
- Why fast: columnar, compressed, vectorized, multi-core.

**Slide 7: dbt layers and tests.**
- Sources, then staging views, then mart tables (daily_cost, daily_unit_cost).
- [about 20] data tests passing, including a reconciliation test.
- Screenshot: terminal showing dbt test PASS.

**Slide 8: First insight.**
- Cost per premium user rose from $[before] to $[after] (about [21]%) after the deployment, while users stayed flat.
- Screenshot: the dashboard (if built).

**Slide 9: Next steps (Weeks 3 and 4).**
- Allocate shared database and compute cost across users in dbt.
- Isolation Forest anomaly detection with a webhook alert (detect the 5 to 7 Nov burst).
- Sankey diagram from total spend to cost per unit.
- Final dashboard.

## B. Live demo script (5 minutes)

| Time | Show | Command or action |
|---|---|---|
| 0:00 | GitHub repo and commit history | Open the repo in the browser, click the commits |
| 0:30 | Project structure | `ls` in the terminal, one line per folder |
| 1:00 | Normalization audit | `python benchmark/normalization_audit.py`, point at the IDENTICAL line |
| 2:00 | Benchmark | `python benchmark/benchmark_query.py`, point at PASS. If the Mac is slow, show the screenshot instead. |
| 3:00 | dbt tests | `cd finopsflow_dbt` then `dbt test`, point at ERROR=0 |
| 4:00 | Dashboard (optional) | `streamlit run dashboard/app.py`, show the jump on 15 Oct |
| 4:40 | Close | One sentence: "Next, anomaly detection and the final dashboard." |

Practise the demo twice. Keep the screenshots open as a backup in case something is slow.

## C. Social media video script (60 to 90 seconds)

Ask your mentor for the required platform, length and tags first.

"Hi, I'm [name], and this is my internship project at Infotact: FinOpsFlow.
Companies spend millions on cloud, but AWS and Azure bills look completely different.
I built a pipeline that converts both into the standard FOCUS format, stores 9.9 million rows in DuckDB, and uses dbt to build tested tables.
The key result: a query summing cost by month runs in [time] seconds, and I can show that cost per premium user rose [21] percent after a deployment.
Next, I'm adding anomaly detection and a Sankey dashboard.
Thanks for watching!"

## D. Viva questions and short answers

1. **What does your project do?** It normalizes AWS and Azure bills into the FOCUS standard, stores them in DuckDB, builds tested dbt models, and computes unit costs such as cost per premium user.
2. **What is FOCUS?** An open standard from the FinOps Foundation that gives every cloud's bill the same column names and meanings.
3. **BilledCost vs EffectiveCost?** BilledCost is the invoice amount. EffectiveCost is the true cost after commitment discounts. AWS effective is lower than billed. Azure reserved usage is billed 0 but its effective cost is above 0.
4. **What is a Savings Plan, and what is a Reservation?** Commitment discounts. A Savings Plan lowers the price of covered usage. A Reservation is prepaid, so the invoice line shows 0.
5. **Why synthetic data?** Real bills are confidential, and synthetic data lets me plant known events and later prove the anomaly detector finds them.
6. **Why a fixed seed?** So every run, and every person, gets identical data.
7. **Why Parquet?** Columnar, compressed, and much faster than CSV for analytics.
8. **Why DuckDB?** An embedded OLAP database. It needs no server, reads Parquet directly, and is fast on aggregations.
9. **What is OLAP?** A database design for big analytical questions over many rows, as opposed to many small transactions.
10. **Why is your benchmark fast?** Only 2 of 19 columns are read, the data is compressed, processed in vectors, and spread across CPU cores.
11. **What is dbt?** A tool that turns SQL SELECT files into tables and views in the right order, with tests and documentation.
12. **Staging vs marts?** Staging is light cleaning (views). Marts are finished aggregates for reports (tables).
13. **What do your tests check?** Not-null and unique keys, valid provider and category values, no negative costs, cost never above list price, and that mart totals equal staging totals.
14. **What did the audit prove?** An EC2 row and an Azure VM row end up with the same 19 FOCUS columns in the same order.
15. **Why did cost per premium user rise only about 21%, not 40%?** Only compute cost rose 40%. Storage, databases and functions did not, so the total rose less.
16. **How did you handle Azure having only a date?** I set the charge period from midnight to the next midnight.
17. **How are the Azure tags handled?** They are JSON text. I extract the team with `json_extract_string`.
18. **What was hardest?** [Your honest answer, for example: understanding the difference between BilledCost and EffectiveCost, or learning dbt.]
19. **What did you learn?** [Your own words: FOCUS, DuckDB, dbt, SQL, Git.]
20. **What is next?** Unit-economics allocation in dbt, Isolation Forest anomaly detection with a webhook, a Sankey diagram, and the final dashboard.

## E. Honest scope notes

- The backend is the DuckDB and dbt pipeline. There is no REST API yet.
- The dashboard is a first version. The Sankey and anomaly alerts come in Week 4.