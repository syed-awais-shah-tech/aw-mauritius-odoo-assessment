{
    'name': 'AW Mauritius - UC4 Foreign Procurement & Customs Tracking',
    'version': '18.0.2.0.0',
    'category': 'Purchase',
    'summary': 'Supplier Cross-Ref PDF, Customs Milestones, Permit Alerts, Import Forecasting & Receiving QC',
    'depends': ['purchase_stock', 'stock_landed_costs', 'mail'],
    'data': [
        'security/ir.model.access.csv',
        'data/ir_cron_data.xml',
        'views/purchase_order_views.xml',
        'views/purchase_report_templates.xml',
        'views/import_forecast_views.xml',
        'views/stock_picking_views.xml',
    ],
    'installable': True,
    'application': False,
    'license': 'LGPL-3',
}
