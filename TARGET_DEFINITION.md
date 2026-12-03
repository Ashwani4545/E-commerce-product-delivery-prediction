# Business target definition and decision log

## Confirmed by the project owner

- `order_date` is the order placement date in the supplied workbook.
- `shipping_date` is the warehouse dispatch date.
- This project measures order-to-dispatch lead time. It does not predict transit time or customer delivery arrival.

## Current analytical label

```python
dispatch_over_5_days = ((shipping_date - order_date).dt.days > 5).astype("int8")
```

- Positive (1): more than five whole days elapsed before dispatch.
- Negative (0): five or fewer whole days elapsed before dispatch.
- The current repository contract is fixed at five days so the target name and API schema remain consistent. Change it only after business approval and a coordinated update to all downstream contracts.

## Still awaiting business confirmation

The project owner has confirmed the meaning of `shipping_date`, but has not confirmed that five days is a contractual or operational SLA. Until a business owner supplies the agreed dispatch commitment, the five-day cutoff is an analytical threshold only.

Before operational use, record:
1. The actual dispatch SLA, including whether it is calendar days or business days.
2. Whether the clock starts at order creation, payment authorization, or order acceptance.
3. The applicable service-level, warehouse, product and region exceptions.
4. How weekends, public holidays, cut-off times, split shipments, cancellations and backorders are handled.
5. Whether an order is considered dispatched at label creation, carrier handover, or warehouse gate-out.

Do not change the target based on an assumption. Update the threshold and event definition only after the business owner confirms them.
