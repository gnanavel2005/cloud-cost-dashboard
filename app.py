"""
Cloud Cost Optimization & Resource Utilization Dashboard
----------------------------------------------------------
Tools: AWS Cost Explorer API, Python (boto3), Streamlit, Plotly

Run:
    streamlit run app.py

Two modes:
  1. DEMO MODE  -> works instantly with generated sample data (no AWS keys needed)
  2. LIVE MODE  -> pulls real data from your AWS account via Cost Explorer + CloudWatch
                   (needs AWS credentials configured -> see README.md)
"""

import datetime as dt
import random

import boto3
import pandas as pd
import plotly.express as px
import streamlit as st

# --------------------------------------------------------------------------
# Page setup
# --------------------------------------------------------------------------
st.set_page_config(
    page_title="Cloud Cost & Utilization Dashboard",
    page_icon="☁️",
    layout="wide",
)

st.title("☁️ Cloud Cost Optimization & Resource Utilization Dashboard")
st.caption("AWS Cost Explorer API · Python · Streamlit")

# --------------------------------------------------------------------------
# Sidebar controls
# --------------------------------------------------------------------------
st.sidebar.header("Settings")

mode = st.sidebar.radio(
    "Data source",
    ["Demo data (no AWS account needed)", "Live AWS account"],
    index=0,
)

days_back = st.sidebar.slider("Days of cost history", 7, 90, 30)

idle_threshold = st.sidebar.slider(
    "Idle CPU threshold (%) — flag instances below this as underutilized",
    1, 30, 10,
)

aws_region = st.sidebar.text_input("AWS Region (live mode)", "us-east-1")

st.sidebar.markdown("---")
st.sidebar.markdown(
    "**Live mode needs:**\n"
    "- AWS credentials set via `aws configure` or env vars\n"
    "- IAM permissions: `ce:GetCostAndUsage`, `ec2:DescribeInstances`, "
    "`cloudwatch:GetMetricStatistics`"
)

# --------------------------------------------------------------------------
# Data functions
# --------------------------------------------------------------------------

def get_demo_cost_data(days: int) -> pd.DataFrame:
    """Generate realistic-looking fake daily cost data by service."""
    random.seed(42)
    services = ["EC2", "S3", "RDS", "Lambda", "CloudFront", "EBS", "VPC"]
    base_cost = {"EC2": 45, "S3": 8, "RDS": 30, "Lambda": 4, "CloudFront": 6, "EBS": 12, "VPC": 3}
    rows = []
    today = dt.date.today()
    for i in range(days):
        day = today - dt.timedelta(days=days - i)
        for svc in services:
            noise = random.uniform(0.7, 1.35)
            trend = 1 + (i / days) * 0.15  # slight upward drift
            cost = round(base_cost[svc] * noise * trend, 2)
            rows.append({"date": day, "service": svc, "cost": cost})
    return pd.DataFrame(rows)


def get_demo_utilization_data() -> pd.DataFrame:
    """Generate fake EC2 instance utilization data."""
    random.seed(7)
    instance_types = ["t3.medium", "t3.large", "m5.xlarge", "m5.large", "c5.large", "r5.large"]
    rows = []
    for i in range(14):
        avg_cpu = round(random.uniform(1, 85), 1)
        avg_mem = round(random.uniform(5, 90), 1)
        rows.append(
            {
                "instance_id": f"i-0demo{i:04d}",
                "instance_type": random.choice(instance_types),
                "avg_cpu_pct": avg_cpu,
                "avg_mem_pct": avg_mem,
                "monthly_cost_est": round(random.uniform(15, 220), 2),
            }
        )
    return pd.DataFrame(rows)


def get_live_cost_data(days: int) -> pd.DataFrame:
    """Pull real daily cost-by-service data from AWS Cost Explorer."""
    client = boto3.client("ce", region_name="us-east-1")  # Cost Explorer is only in us-east-1
    end = dt.date.today()
    start = end - dt.timedelta(days=days)

    response = client.get_cost_and_usage(
        TimePeriod={"Start": start.isoformat(), "End": end.isoformat()},
        Granularity="DAILY",
        Metrics=["UnblendedCost"],
        GroupBy=[{"Type": "DIMENSION", "Key": "SERVICE"}],
    )

    rows = []
    for period in response["ResultsByTime"]:
        date = period["TimePeriod"]["Start"]
        for group in period["Groups"]:
            service = group["Keys"][0]
            cost = float(group["Metrics"]["UnblendedCost"]["Amount"])
            if cost > 0:
                rows.append({"date": date, "service": service, "cost": round(cost, 2)})
    return pd.DataFrame(rows)


def get_live_utilization_data(region: str) -> pd.DataFrame:
    """Pull real EC2 instance list + average CPU utilization from CloudWatch."""
    ec2 = boto3.client("ec2", region_name=region)
    cw = boto3.client("cloudwatch", region_name=region)

    instances = []
    paginator = ec2.get_paginator("describe_instances")
    for page in paginator.paginate(Filters=[{"Name": "instance-state-name", "Values": ["running"]}]):
        for reservation in page["Reservations"]:
            for inst in reservation["Instances"]:
                instances.append(
                    {"instance_id": inst["InstanceId"], "instance_type": inst["InstanceType"]}
                )

    end = dt.datetime.utcnow()
    start = end - dt.timedelta(days=14)
    rows = []
    for inst in instances:
        metrics = cw.get_metric_statistics(
            Namespace="AWS/EC2",
            MetricName="CPUUtilization",
            Dimensions=[{"Name": "InstanceId", "Value": inst["instance_id"]}],
            StartTime=start,
            EndTime=end,
            Period=86400,
            Statistics=["Average"],
        )
        datapoints = metrics.get("Datapoints", [])
        avg_cpu = round(sum(d["Average"] for d in datapoints) / len(datapoints), 1) if datapoints else 0.0
        rows.append(
            {
                "instance_id": inst["instance_id"],
                "instance_type": inst["instance_type"],
                "avg_cpu_pct": avg_cpu,
                "avg_mem_pct": None,  # needs CloudWatch Agent installed; not available by default
                "monthly_cost_est": None,  # join with Cost Explorer resource-level data if needed
            }
        )
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------
# Load data
# --------------------------------------------------------------------------
is_demo = mode.startswith("Demo")

try:
    if is_demo:
        cost_df = get_demo_cost_data(days_back)
        util_df = get_demo_utilization_data()
    else:
        with st.spinner("Pulling live data from AWS..."):
            cost_df = get_live_cost_data(days_back)
            util_df = get_live_utilization_data(aws_region)
        if cost_df.empty:
            st.warning("No cost data returned. Falling back to demo data.")
            cost_df = get_demo_cost_data(days_back)
except Exception as e:
    st.error(f"Couldn't reach AWS ({e}). Showing demo data instead.")
    cost_df = get_demo_cost_data(days_back)
    util_df = get_demo_utilization_data()

cost_df["date"] = pd.to_datetime(cost_df["date"])

# --------------------------------------------------------------------------
# KPI row
# --------------------------------------------------------------------------
total_cost = cost_df["cost"].sum()
avg_daily_cost = cost_df.groupby("date")["cost"].sum().mean()
top_service = cost_df.groupby("service")["cost"].sum().idxmax()
underutilized_count = (util_df["avg_cpu_pct"] < idle_threshold).sum() if not util_df.empty else 0

k1, k2, k3, k4 = st.columns(4)
k1.metric("Total Cost (period)", f"${total_cost:,.2f}")
k2.metric("Avg Daily Cost", f"${avg_daily_cost:,.2f}")
k3.metric("Top Service", top_service)
k4.metric("Underutilized Instances", f"{underutilized_count}", help=f"CPU below {idle_threshold}%")

st.markdown("---")

# --------------------------------------------------------------------------
# Cost trend chart
# --------------------------------------------------------------------------
st.subheader("💰 Daily Cost Trend by Service")
daily_service = cost_df.groupby(["date", "service"], as_index=False)["cost"].sum()
fig_trend = px.area(
    daily_service, x="date", y="cost", color="service",
    title=None,
)
fig_trend.update_layout(legend_title_text="Service", margin=dict(t=10))
st.plotly_chart(fig_trend, use_container_width=True)

# --------------------------------------------------------------------------
# Cost breakdown pie + bar
# --------------------------------------------------------------------------
col1, col2 = st.columns(2)

with col1:
    st.subheader("📊 Cost Share by Service")
    svc_totals = cost_df.groupby("service", as_index=False)["cost"].sum().sort_values("cost", ascending=False)
    fig_pie = px.pie(svc_totals, names="service", values="cost", hole=0.4)
    st.plotly_chart(fig_pie, use_container_width=True)

with col2:
    st.subheader("📈 Total Cost per Service")
    fig_bar = px.bar(svc_totals, x="service", y="cost", color="service", text_auto=".2s")
    fig_bar.update_layout(showlegend=False)
    st.plotly_chart(fig_bar, use_container_width=True)

st.markdown("---")

# --------------------------------------------------------------------------
# Resource utilization section
# --------------------------------------------------------------------------
st.subheader("🖥️ EC2 Resource Utilization")

if not util_df.empty:
    fig_util = px.scatter(
        util_df, x="avg_cpu_pct", y="avg_mem_pct" if util_df["avg_mem_pct"].notna().any() else "avg_cpu_pct",
        size="monthly_cost_est" if util_df["monthly_cost_est"].notna().any() else None,
        color="instance_type", hover_data=["instance_id"],
        labels={"avg_cpu_pct": "Avg CPU %", "avg_mem_pct": "Avg Memory %"},
    )
    fig_util.add_vline(x=idle_threshold, line_dash="dash", line_color="red",
                        annotation_text="Idle threshold")
    st.plotly_chart(fig_util, use_container_width=True)

    st.markdown("#### ⚠️ Underutilized Instances (candidates to downsize / stop)")
    flagged = util_df[util_df["avg_cpu_pct"] < idle_threshold].sort_values("avg_cpu_pct")
    if flagged.empty:
        st.success("No underutilized instances found at this threshold.")
    else:
        st.dataframe(flagged, use_container_width=True, hide_index=True)
        potential_savings = flagged["monthly_cost_est"].sum() if flagged["monthly_cost_est"].notna().any() else None
        if potential_savings:
            st.info(f"💡 Estimated potential monthly savings if these are downsized/stopped: **${potential_savings:,.2f}**")
else:
    st.info("No utilization data available.")

# --------------------------------------------------------------------------
# Raw data (optional)
# --------------------------------------------------------------------------
with st.expander("🔍 View raw cost data"):
    st.dataframe(cost_df, use_container_width=True, hide_index=True)

with st.expander("🔍 View raw utilization data"):
    st.dataframe(util_df, use_container_width=True, hide_index=True)
