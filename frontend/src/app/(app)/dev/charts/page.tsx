"use client";

import { notFound } from "next/navigation";

import { ResultChart } from "@/components/ResultChart";

export default function DevChartsPage() {
  if (process.env.NODE_ENV === "production") {
    notFound();
  }

  return (
    <div className="flex-1 p-6 max-w-5xl mx-auto w-full space-y-8">
      <div>
        <h1 className="text-2xl font-semibold">Chart Gallery (Dev)</h1>
        <p className="text-sm text-muted-foreground">
          Fixture check for number, bar, line, pie, and scatter chart_spec rendering.
        </p>
      </div>

      <section className="space-y-2">
        <h2 className="text-sm font-medium">Number</h2>
        <ResultChart
          chartSpec={{ type: "number", y: ["total_revenue"], title: "Total Revenue (BRL)" }}
          columns={[{ name: "total_revenue", type: "number" }]}
          rows={[[13591643.7]]}
        />
      </section>

      <section className="space-y-2">
        <h2 className="text-sm font-medium">Bar (long labels)</h2>
        <ResultChart
          chartSpec={{ type: "bar", x: "category", y: ["revenue"] }}
          columns={[
            { name: "category", type: "string" },
            { name: "revenue", type: "number" },
          ]}
          rows={[
            ["health_beauty_products", 1258681],
            ["watches_gifts_accessories", 1205005],
            ["bed_bath_table_linens", 1036988],
            ["sports_leisure_equipment", 988048],
            ["computers_accessories", 911954],
          ]}
        />
      </section>

      <section className="space-y-2">
        <h2 className="text-sm font-medium">Line</h2>
        <ResultChart
          chartSpec={{ type: "line", x: "month", y: ["orders"] }}
          columns={[
            { name: "month", type: "date" },
            { name: "orders", type: "number" },
          ]}
          rows={[
            ["2018-01-01", 7269],
            ["2018-02-01", 6728],
            ["2018-03-01", 7211],
            ["2018-04-01", 6939],
            ["2018-05-01", 6873],
          ]}
        />
      </section>

      <section className="space-y-2">
        <h2 className="text-sm font-medium">Pie</h2>
        <ResultChart
          chartSpec={{ type: "pie", x: "payment_type", y: ["count"] }}
          columns={[
            { name: "payment_type", type: "string" },
            { name: "count", type: "number" },
          ]}
          rows={[
            ["credit_card", 76795],
            ["boleto", 19784],
            ["voucher", 5775],
            ["debit_card", 1529],
          ]}
        />
      </section>

      <section className="space-y-2">
        <h2 className="text-sm font-medium">Scatter</h2>
        <ResultChart
          chartSpec={{ type: "scatter", x: "price", y: ["freight_value"] }}
          columns={[
            { name: "price", type: "number" },
            { name: "freight_value", type: "number" },
          ]}
          rows={[
            [29.9, 12.5],
            [59.9, 15.2],
            [120.0, 21.0],
            [250.0, 34.8],
            [499.0, 48.0],
          ]}
        />
      </section>
    </div>
  );
}
