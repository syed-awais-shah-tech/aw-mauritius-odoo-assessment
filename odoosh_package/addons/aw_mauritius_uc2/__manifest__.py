{
    'name': 'AW Mauritius - UC2 Commercial Order-to-Cash',
    'version': '20.0.2.0.0',
    'author': 'AW Mauritius',
    'category': 'Sales',
    'summary': '16% Gross Margin Guardrail, BDM Hold Approval, Mandatory Peer Review & Credit/Delivery Hold',
    'depends': ['sale_management', 'sale_margin', 'account', 'stock', 'sale_stock'],
    'data': [
        'security/uc2_security.xml',
        'views/sale_order_views.xml',
        'views/stock_picking_views.xml',
    ],
    'installable': True,
    'application': False,
    'license': 'LGPL-3',
}
