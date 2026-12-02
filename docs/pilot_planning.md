# Pilot planning

How to get the information the pricing simulation currently assumes (price sensitivity, willingness to pay, flexibility) from a real pilot at B4L. In short: run a small, controlled price test at the club, log what players look at and not only what they book, then fit the same scoring formula to that data. Each assumption in the simulator maps to something you can observe.

## What to measure and how

| Simulator assumption | What to collect in the pilot | How to estimate it |
|---|---|---|
| Price sensitivity per segment (the k range and the elasticities) | Real price changes on selected slots, with bookings, fill and revenue | Compare fill at the test price with fill at the tariff |
| Willingness to pay (average and spread per segment) | Who saw a slot's price and booked, and who saw it and left | Choice model on views and bookings |
| Flexibility and the cost of moving time | Which time a player searched for compared with the time they booked | Same choice model (the time-shift term) |
| Demand not visible today | Turned-away requests, waitlist entries, phone requests at reception | Counted directly |

## 1. A randomised price test (the most important part)

The real-world version of the 4 simulated replays:

- **Start with off-peak slots only:** weekday daytime and lunch, where there is spare capacity and less risk of upsetting evening regulars.
- **Use small moves,** for example the tariff, -10% and -20%, assigned at random by day and hour (like the simulator's `exploration_price_grid`), so weather and calendar effects average out.
- **Keep the demo's guardrails.** Pass holders, family rates, courses and club blocks are never re-priced. Prices are published in advance, so nobody sees a price change after booking.
- **Plan for 8 to 12 weeks.** With 16 courts there are only around 10 lunch slot-hours a week, so results are noisy and several weeks are needed per price level.

Comparing fill at each price, adjusted for weather, school holidays and the usual fill rate, gives a real price sensitivity per tier. That replaces the assumed low, mid and high scenarios with a measured range.

## 2. Log views, not only bookings

Today the data only shows bookings that happened. To estimate willingness to pay and flexibility, the requests that didn't turn into bookings are needed too. Ask B4L's booking platform (Deciplus) whether it can export:

- **slot views or searches:** who looked at which time and which price was shown;
- **the outcome:** booked, booked a different time, or left without booking;
- **reception logs:** phone requests the club couldn't serve.

From that, a standard choice model (multinomial logit) estimates exactly the terms in the simulator's formula:

- how much price lowers the chance of booking (sensitivity);
- how much moving away from the wanted time lowers it (the cost of shifting);
- how both differ by segment (pass type, usual time slot, age band).

**If the platform can't log views,** use a simpler substitute: offer a visible nudge such as "CHF 4 cheaper at 13:00" and measure how often players take it. That still gives a direct estimate of flexibility.

## 3. Before the pilot: a cheap starting point

A short member survey can set realistic starting values in about two weeks:

- **price thresholds:** "At what price would lunch be too expensive?" (Van Westendorp method);
- **trade-off questions:** price against time against court.

What people say in surveys overstates what they do, but it narrows the assumed sensitivity range before any real price changes.

## 4. Feed the results back into the demo

1. Replace `WTP_PARAMS`, `FLEXIBLE_SHARE`, `SHIFT_COST_PER_HOUR` and the k range in the code with the measured values.
2. Retrain the fill model on the real price-test data instead of simulated replays.
3. Rerun the backtest (`03c`), so the revenue range rests on B4L's own data.

## Open question for B4L

Does the booking platform record views and searches, or only completed bookings? This decides whether the full choice model is possible, or whether the pilot relies on the price test and nudges.
