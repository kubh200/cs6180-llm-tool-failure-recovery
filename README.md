
# Evaluating Recovery Strategies for LLM Agents Under Tool Failures

**CS6180: Generative AI — Fall 2026**  
**Author:** Zijie Chen  
**Northeastern University**

## 1. Project Overview

This project studies how Large Language Model (LLM) agents make decisions when external tools return errors or incorrect information.

I compare four recovery strategies:

- **Baseline:** Makes decisions using the original tool results without retrying or additional verification.
- **Retry:** Retries inventory requests when a timeout occurs, with up to three additional attempts.
- **Self-Checking:** Uses an additional LLM verification step to review the initial decision and tool results.
- **Cross-Checking:** Uses a separate stock-record tool to verify inventory information and make a final decision.

The project uses a simulated retail inventory system. Each agent must decide whether an order can be shipped based on the requested quantity and available inventory.

The research question is:

**How do different recovery strategies affect task accuracy and computational cost when LLM agents encounter tool failures?**

## 2. Project Structure

```text
cs6180-final-project/
│
├── agents/
│   ├── baseline_agent.py
│   ├── retry_agent.py
│   ├── self_checking_agent.py
│   └── cross_checking_agent.py
│
├── tools/
│   ├── retail_tools.py
│   └── fault_injection.py
│
├── experiments/
│   ├── pilot_benchmark.py
│   └── full_benchmark.py
│
├── data/
│   └── scenarios.json
│
├── results/
│   └── pilot_results.csv
│
├── tests/
│   ├── test_retail_tools.py
│   └── test_fault_injection.py
│
├── generate_dataset.py
├── main.py
├── requirements.txt
└── README.md
```

### Main Components

**agents/**

Contains the implementations of the four recovery strategies. Each agent uses the OpenAI Responses API to perform the shipping decision task.

**tools/**

- `retail_tools.py`: Implements the order, inventory, and stock-record tools.
- `fault_injection.py`: Simulates timeout failures and silent inventory errors.

**experiments/**

- `pilot_benchmark.py`: Runs the initial small-scale experiments.
- `full_benchmark.py`: Runs the full benchmark, records evaluation metrics, and supports resuming interrupted experiments.

**data/**

Contains 120 generated retail order scenarios.

**tests/**

Contains tests for retail tools and fault injection.

**results/**

Contains saved experiment results. The full benchmark runner generates additional CSV files in this folder.

## 3. Dataset and Fault Injection

I generated 120 synthetic retail order scenarios using a random seed of 42.

The dataset contains:

- 40 sufficient-stock orders
- 40 insufficient-stock orders
- 40 exact-stock orders

The correct shipping decision is determined by:

```text
CAN_SHIP: YES  if available inventory >= requested quantity
CAN_SHIP: NO   otherwise
```

The project includes three types of experimental conditions.

**Clean Condition**

All tools return correct information without injected failures.

**Timeout Failures**

The inventory tool can return a `TIMEOUT` error. The experiment tests timeout probabilities of 20%, 50%, and 80%.

**Silent Faults**

The inventory tool returns an incorrect inventory value without an error message.

The experiment tests:

- Fault rates: 20%, 50%, and 100%
- Error magnitudes: 1, 5, and 15 units

A fixed seed and SHA-256 hashing make the fault injection reproducible across strategies.

## 4. Installation

### Requirements

- Python 3.10 or newer
- OpenAI API access
- Python packages listed in `requirements.txt`

Install the required packages:

```bash
python -m pip install -r requirements.txt
```

### Environment Variables

Create a `.env` file in the project root:

```env
OPENAI_API_KEY=your_api_key_here
OPENAI_MODEL=gpt-6-luna
```

The original experiments used the model identifier `gpt-6-luna`. If this model is unavailable in your API environment, configure a supported model instead.

**Do not upload your `.env` file or API key to GitHub.**

## 5. Running the Project

Run the following commands from the project root directory.

### Generate the Dataset

```bash
python generate_dataset.py
```

This generates the 120 retail order scenarios and saves them to `data/scenarios.json`.

### Test the Retail Tools

```bash
python main.py
```

### Run Local Unit Tests

```bash
python -m pytest tests -q
```

### Test an Individual Agent

For example:

```bash
python test_baseline.py
python test_retry.py
python test_self_checking.py
python test_cross_checking.py
```

These agent tests require an OpenAI API key and may incur API charges.

### Run the Full Benchmark

First, check the experiment configuration without making API calls:

```bash
python -m experiments.full_benchmark --run-name reproduction_v1 --dry-run
```

Run a small test:

```bash
python -m experiments.full_benchmark --run-name reproduction_v1 --max-runs 8
```

To run all remaining combinations:

```bash
python -m experiments.full_benchmark --run-name reproduction_v1 --max-runs 0 --confirm-all
```

The full experiment contains 6,240 agent runs and requires paid API calls.

The benchmark automatically saves results to CSV files and supports resuming interrupted experiments by skipping previously recorded run IDs.

## 6. Experimental Results

The final benchmark evaluated four strategies across:

- 120 retail orders
- 13 experimental conditions
- 4 recovery strategies
- 6,240 total agent runs

### Overall Performance

| Strategy | Task Accuracy | Avg. Tokens | Avg. Tool Calls |
|---|---:|---:|---:|
| Baseline | 76.03% | 814 | 2.00 |
| Retry | 83.78% | 813 | 2.23 |
| Self-Checking | 76.03% | 1,257 | 2.00 |
| Cross-Checking | 100.00% | 1,556 | 3.00 |

### Key Findings

1. Retry improved accuracy when inventory requests experienced temporary timeouts.

2. Self-Checking did not improve accuracy compared with Baseline because it verified the same tool information without obtaining new evidence.

3. Cross-Checking achieved the highest accuracy by using a trusted secondary stock-record source, but required additional tokens and tool calls.

4. In 206 decision-flipping silent-fault cases, Baseline, Retry, and Self-Checking made incorrect decisions, while Cross-Checking recovered the correct decision.

## 7. Limitations

The results come from a controlled simulation rather than a production inventory system.

The independent stock-record tool always returns correct information, which contributes to the perfect accuracy of Cross-Checking.

Timeouts are simulated without real network waiting time, so measured latency does not fully represent real-world service delays.

The project also uses one synthetic dataset and one deterministic fault schedule rather than multiple random seeds.

## 8. Future Work

Future improvements could include:

- Testing faults in both primary and secondary inventory sources.
- Evaluating larger and more complex datasets.
- Introducing realistic network delays and retry backoff.
- Testing write operations with idempotency protection.
- Comparing additional models and random seeds.