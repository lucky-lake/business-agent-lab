# Decision model starter

This folder lets you send a question to a decision model and read the answer. A decision model does not write text. It answers a typed question about some text, and each answer comes with a probability.

The model here is Perplexity Decider V1.3, which is free on OpenRouter.

## What you need

- Python 3. Check with `python3 --version`. On Windows the command may be `python`.
- A free OpenRouter account and a key. Create the key at https://openrouter.ai/keys.

## Set up the key

1. Copy the file `.env.example` and name the copy `.env`.
2. Open `.env` and paste your key after the equals sign.

Keep the key to yourself. Do not put `.env` in a shared folder or a repository.

## Run the three examples

Run each command in this folder.

```
python3 decide.py examples/1-choice.json
python3 decide.py examples/2-score.json
python3 decide.py examples/3-noul.json
```

Each example is one request. A request has two parts:

- `state` is the text the model reads, such as a customer message.
- `questions` holds the questions. Each question has a type.

| Example | Type | The question | The answer |
| --- | --- | --- | --- |
| 1 | Choice | Which team should answer the message? | One option from your list, with a probability for each option |
| 2 | Score | How urgent is the message? | A position on your ordered list of levels, counted from 0 |
| 3 | Noul | Does the refund policy cover this refund? | The probability that the statement is true, from 0 to 1 |

The customer message is the same in all three examples: headphones that arrived in a crushed box.

## Try these

1. Open `examples/1-choice.json` and change the customer message. Write a message about a late delivery, then run the example again. Does the model choose another team?
2. Write a message that fits two teams. Look at the probabilities. How sure is the model?
3. In `examples/3-noul.json`, the answer is about 0.3. Would you let a program pay the refund at 0.3? At which number would you let the program pay without asking a human? This number is the cut-off, and you choose it, not the model.
4. Add a second question to one file and run the file again. Check whether the answer to the first question changed.
5. Run one example three times. Do the answers stay the same?

## Good to know

- The model reads only what is in `state`. The model does not know your company, your policy, or yesterday's messages unless you put them in the request.
- An answer is a probability, not a fact. Check a decision model against answers from a human before you trust the model, as you would check any judge.
- Other decision models work with the same script. Name the model with `--model`, for example `python3 decide.py examples/1-choice.json --model typesafe/jev-1.14`. Run `python3 decide.py --help` to see the options. Most other models cost money.
- The customer messages and the refund policy come from the OpenRouter cookbook "Gate Agent Tool Calls with Jev".
