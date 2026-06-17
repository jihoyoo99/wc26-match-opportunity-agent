"""Pricing.

PriceProvider interface with get_anchor(match) and get_estimated_price(match,
context). Default EstimatedPriceProvider: anchor = FIFA face value by category;
estimate = anchor x transparent premium; is_estimate is always True.
"""
