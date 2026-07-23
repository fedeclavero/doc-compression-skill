# Configuring the retry middleware

## Overview

This guide will show you how to configure the retry middleware. Before we begin, it is worth noting that this section covers only the synchronous transport; the asynchronous transport is documented separately in the next chapter, which we will explore later.

The retry middleware is, quite frankly, one of the most incredibly useful components in the entire request pipeline. It wraps any transport and re-issues failed requests according to a configurable policy.

## Basic usage

Wrap your transport and pass a policy:

```python
from httpclient import Client, RetryPolicy

client = Client(
    transport=HTTPTransport(),
    retry=RetryPolicy(max_attempts=3, backoff="exponential"),
)
```

That is really all you need for the vast majority of ordinary, everyday use cases.

## Policy options

| Option | Type | Default | Description |
|---|---|---|---|
| `max_attempts` | int | 3 | Total attempts, including the first |
| `backoff` | str | `"exponential"` | One of `constant`, `linear`, `exponential` |
| `base_delay` | float | 0.5 | Seconds before the second attempt |
| `max_delay` | float | 30.0 | Upper bound on any single delay |
| `jitter` | bool | True | Randomize delays to avoid thundering herd |
| `retry_on` | list | `[502, 503, 504]` | Status codes that trigger a retry |

## Which requests are retried

Only idempotent methods are retried by default: `GET`, `HEAD`, `PUT`, `DELETE` and `OPTIONS`. `POST` and `PATCH` are not retried, because re-issuing them may duplicate side effects.

To retry non-idempotent methods you must opt in explicitly and supply an idempotency key:

```python
RetryPolicy(max_attempts=3, retry_methods=["POST"], idempotency_header="Idempotency-Key")
```

> **Warning:** enabling `POST` retries without a server that honours idempotency keys will cause duplicate writes. This is the single most common misconfiguration reported against this library.

## Deprecations

- `RetryPolicy(retries=N)` is deprecated since 4.2 and will be removed in 6.0. Use `max_attempts=N+1`.
- `backoff="fibonacci"` is deprecated since 5.1. Use `backoff="exponential"` with a lower `base_delay`.

## Troubleshooting

If retries are not firing at all, check the following in order:

1. Confirm the status code is in `retry_on`.
2. Confirm the HTTP method is in `retry_methods`.
3. Confirm the total timeout is longer than the sum of the backoff delays; a short global timeout silently cancels pending retries.
4. Confirm the middleware is registered before the logging middleware, not after.

As we mentioned above at the beginning of this document, the asynchronous transport uses a different code path. If you are debugging an async client, none of the steps in this section apply.
