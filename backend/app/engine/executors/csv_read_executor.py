import csv
from .base import BaseExecutor


class CsvReadExecutor(BaseExecutor):
    async def execute(self, page, params, resolver):
        file_path = resolver.resolve(params.get("filePath"))
        variable_name = params.get("outputVariable", "csv_data")

        with open(file_path, "r", encoding="utf-8") as f:
            reader = csv.reader(f)
            data = [row for row in reader]

        resolver.context[variable_name] = data
        return {"status": "success", "row_count": len(data)}
