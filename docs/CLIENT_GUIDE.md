# Client guide: AI Data Analyst + Power BI

## 30-second pitch

> "Ask your sales or operations data a question in plain English: 'revenue by region', 'top 5 products', 'monthly trend'. In seconds you get a table, a chart and a short summary. Every number comes from real calculations on your data, and you can see exactly how it was calculated. For the reports you look at every week, I build a Power BI dashboard on the same data."

## Who it is for

- **Small online shops and retailers:** sales by product, region, channel, month
- **Operations and finance teams:** quick answers from exports (ERP, shop system, CRM) without waiting for a report
- **Managers** who want a weekly dashboard plus the freedom to ask ad-hoc questions

## Questions clients ask

**"Can the AI make up numbers?"**
No, the numbers don't come from the AI. The AI writes a small calculation (pandas code), the calculation runs on your data, and the result is shown. The written summary is then checked: any number that isn't in the result table is flagged.

**"Is my data sent to an AI company?"**
Only the column names, types and a few example values, plus the small result table for the summary. The full file stays on your computer. With a local AI model (Ollama), nothing leaves your computer at all.

**"Is it safe to run AI-written code?"**
The code is checked before it runs: no file access, no internet, no system commands, no imports. It runs separately, on a copy of your data, with a time limit. You can always see the code.

**"What data works?"**
Any CSV export with a header row (Excel can save as CSV). Dates are recognised automatically. Up to a few hundred thousand rows works well. For bigger data, I connect it to a database instead.

**"Do I need Power BI?"**
No. The AI analyst works on its own in the browser. Power BI is for the fixed dashboard you open every Monday. Power BI Desktop is free; sharing reports online needs a Microsoft license.

**"What if the answer is wrong?"**
The code is shown under every answer, so a wrong column or filter is easy to spot. The demo answers simple questions only; with Gemini or a local model it handles more complex ones.

## Demo script (2 minutes)

1. Open the app with the fictional demo shop data. Point at the sidebar: 1,883 order lines, the columns.
2. Click **Revenue by region**. Show the bar chart, the table and the insight with the green "Numbers check".
3. Open **Code that produced these numbers**: "this is exactly how the number was calculated".
4. Click **Monthly revenue trend**: it automatically becomes a line chart, with the change over two years.
5. Type "top 5 products by revenue" in the chat box.
6. Show the Power BI dashboard screenshot: "for the weekly report, the same data in Power BI".
7. If the client brought a CSV, upload it and ask one question about it.
