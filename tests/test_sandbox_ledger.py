from app.sandbox_ledger import facts,summarize

SUB="I-TEST123"
def event(id,kind,resource):
    return facts({"id":id,"event_type":kind,"resource":resource})

def test_refund_before_sale_and_duplicate_sales():
    refund=event("WH-R","PAYMENT.SALE.REFUNDED",{"sale_id":"SALE1"})
    sale=event("WH-S","PAYMENT.SALE.COMPLETED",{"billing_agreement_id":SUB,"id":"SALE1","amount":{"currency":"USD","total":"300.00"}})
    duplicate=event("WH-S2","PAYMENT.SALE.COMPLETED",{"billing_agreement_id":SUB,"id":"SALE1","amount":{"currency":"USD","total":"300.00"}})
    cancel=event("WH-C","BILLING.SUBSCRIPTION.CANCELLED",{"id":SUB})
    row=summarize([(SUB,"professional")],[refund,sale,cancel,duplicate])[SUB]
    assert row["unique_verified_sales"]==1
    assert row["payment_state"]=="review_required"
    assert row["subscription_state"]=="cancelled"

def test_wrong_currency_or_amount_never_verifies():
    rows=[event("WH-1","PAYMENT.SALE.COMPLETED",{"billing_agreement_id":SUB,"id":"SALE1","amount":{"currency":"EUR","total":"300.00"}}),
        event("WH-2","PAYMENT.SALE.COMPLETED",{"billing_agreement_id":SUB,"id":"SALE2","amount":{"currency":"USD","total":"299.99"}})]
    assert summarize([(SUB,"professional")],rows)[SUB]["payment_state"]=="pending"

def test_unrelated_event_cannot_change_subscription():
    rows=[event("WH-1","BILLING.SUBSCRIPTION.CANCELLED",{"id":"I-OTHER"})]
    assert summarize([(SUB,"professional")],rows)[SUB]["subscription_state"]=="pending"
