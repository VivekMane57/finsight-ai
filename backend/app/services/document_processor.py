import fitz


class DocumentProcessor:

    @staticmethod
    def extract_pdf_text(file_path: str):
        # Pages are joined with a form feed so chunking knows where each one starts.
        with fitz.open(file_path) as document:
            return "\f".join(page.get_text().replace("\f", " ") for page in document)