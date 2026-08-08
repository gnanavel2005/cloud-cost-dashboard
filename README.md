# Cloud Cost Optimization & Resource Utilization Dashboard

A Streamlit dashboard that visualizes AWS spend (via **Cost Explorer API**) and
flags underutilized EC2 instances (via **CloudWatch**) so you can spot
cost-saving opportunities.

## Features
- Daily cost trend by AWS service (stacked area chart)
- Cost share breakdown (pie + bar)
- EC2 CPU/memory utilization scatter plot
- Auto-flags "idle" instances below a CPU threshold you set
- Estimated potential savings from downsizing/stopping idle instances
- **Demo mode** — works instantly with generated sample data, no AWS account needed
- **Live mode** — pulls real data from your AWS account

## 1. Setup

```bash
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

## 2. Run (Demo mode — no AWS needed)

```bash
streamlit run app.py
```

Select **"Demo data"** in the sidebar. That's it — you'll see a fully working
dashboard with realistic sample numbers. Good for your presentation/demo if
you don't have (or don't want to use) a real AWS account.

## 3. Run with real AWS data (Live mode)

### a) Configure AWS credentials
```bash
aws configure
```
Enter your AWS Access Key, Secret Key, and default region.

(Alternative: set env vars `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`,
`AWS_DEFAULT_REGION`.)

### b) IAM permissions needed
Attach a policy with at least:
```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "ce:GetCostAndUsage",
        "ec2:DescribeInstances",
        "cloudwatch:GetMetricStatistics"
      ],
      "Resource": "*"
    }
  ]
}
```
Note: Cost Explorer must be **enabled once** in the AWS Billing console
(Billing → Cost Explorer → Enable) before the API returns data — this can
take up to 24 hours the first time.

### c) Run the app
```bash
streamlit run app.py
```
Select **"Live AWS account"** in the sidebar and enter your region.

## Project structure
```
cloud-cost-dashboard/
├── app.py             # Main Streamlit app
├── requirements.txt   # Python dependencies
└── README.md
```

## Ideas to extend this micro-project
- Add S3 bucket size/storage-class analysis for storage cost optimization
- Add RDS instance utilization (CPU, connections) alongside EC2
- Add cost anomaly detection (AWS Cost Anomaly Detection API)
- Add budget alerts (AWS Budgets API)
- Swap Streamlit charts for a Power BI report fed by a scheduled Python
  script that exports Cost Explorer data to CSV/Parquet
- Schedule the data pull with a cron job / AWS Lambda and store results in
  S3 or a small database so the dashboard loads instantly
