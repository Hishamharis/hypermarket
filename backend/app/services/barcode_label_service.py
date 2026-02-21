import io
import math
from typing import List
from weasyprint import HTML, CSS
from app.models.inventory import Product

class BarcodeLabelService:
    @staticmethod
    def generate_avery_5160_pdf(products: List[Product], skip_labels: int = 0) -> bytes:
        """
        Generates an Avery 5160 compatible PDF with product barcodes.
        Avery 5160 specs:
        - Page: US Letter (8.5 x 11 inches)
        - 30 labels per page (3 columns x 10 rows)
        - Label size: 1" x 2.625"
        """
        # Build the HTML content
        html_blocks = []
        
        # Add empty blocks to skip labels (e.g., if printing on a partially used sheet)
        for _ in range(skip_labels):
            html_blocks.append('<div class="label empty"></div>')
            
        # Add product labels
        for p in products:
            img_src = f"/api/products/{p.id}/barcode.png" # Assuming absolute URL resolution or custom fetcher
            # Actually for weasyprint it's better to use base64 or a local file path if we can.
            # But since we already have base64 generation in sku_service, let's just generate it inline!
            
            from app.services.sku_service import generate_barcode_string
            import barcode
            from barcode.writer import ImageWriter
            
            # Generate the barcode image inline as base64
            bclass = barcode.get_barcode_class('code128')
            writer = ImageWriter()
            # Remove text under barcode, we'll render it ourselves
            writer.set_options({'write_text': False, 'module_height': 12.0, 'module_width': 0.2})
            bcode = bclass(p.barcode or generate_barcode_string(str(p.id)), writer=writer)
            
            buffer = io.BytesIO()
            bcode.write(buffer)
            import base64
            img_b64 = base64.b64encode(buffer.getvalue()).decode('utf-8')
            img_data_uri = f"data:image/png;base64,{img_b64}"
            
            name = p.name[:25] + "..." if len(p.name) > 25 else p.name
            price = f"${p.selling_price:.2f}"
            
            label_html = f"""
            <div class="label">
                <div class="product-name">{name}</div>
                <img class="barcode-img" src="{img_data_uri}" />
                <div class="meta-row">
                    <span class="sku">SKU: {p.sku}</span>
                    <span class="price">{price}</span>
                </div>
            </div>
            """
            html_blocks.append(label_html)
            
        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="utf-8">
            <title>Barcode Labels</title>
        </head>
        <body>
            <div class="page">
                {''.join(html_blocks)}
            </div>
        </body>
        </html>
        """
        
        # CSS for Avery 5160
        css_content = """
        @page {
            size: letter;
            margin: 0.5in 0.1875in;
        }
        body {
            font-family: 'Helvetica Neue', Helvetica, Arial, sans-serif;
            margin: 0;
            padding: 0;
            background: white;
        }
        .page {
            width: 100%;
            display: flex;
            flex-wrap: wrap;
            align-content: flex-start;
        }
        .label {
            width: 2.625in;
            height: 1.0in;
            margin: 0 0.05in;
            box-sizing: border-box;
            float: left;
            text-align: center;
            overflow: hidden;
            padding: 0.05in;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
        }
        .empty {
            border: none;
            background: transparent;
        }
        .product-name {
            font-size: 8pt;
            font-weight: bold;
            line-height: 1.1;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }
        .barcode-img {
            max-width: 90%;
            height: 0.5in;
            object-fit: contain;
            margin: 0 auto;
        }
        .meta-row {
            display: flex;
            justify-content: space-between;
            font-size: 7pt;
            font-weight: bold;
            padding: 0 0.1in;
            margin-top: 1px;
        }
        """

        pdf_bytes = HTML(string=html_content).write_pdf(stylesheets=[CSS(string=css_content)])
        return pdf_bytes
