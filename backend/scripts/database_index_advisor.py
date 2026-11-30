#!/usr/bin/env python3
"""
Kilo Upgrade #25: Database Index Advisor
Analyzes query patterns and suggests missing indexes.
"""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path
from typing import List, Dict

BACKEND_DIR = Path(__file__).parent.parent


def find_test_databases() -> List[Path]:
    """Find SQLite test databases."""
    dbs = []
    for pattern in ["*.db", "test_*.db", "*test*.db"]:
        dbs.extend(BACKEND_DIR.glob(pattern))
        dbs.extend((BACKEND_DIR / "tests").glob(pattern))
    return list(set(dbs))


def analyze_sqlite_indexes(db_path: Path) -> List[Dict]:
    """Analyze SQLite database for missing indexes."""
    recommendations = []
    
    try:
        conn = sqlite3.connect(str(db_path))
        cursor = conn.cursor()
        
        # Get all tables
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")
        tables = [row[0] for row in cursor.fetchall()]
        
        for table in tables:
            # Get table info
            cursor.execute(f"PRAGMA table_info({table})")
            columns = cursor.fetchall()
            column_names = [col[1] for col in columns]
            
            # Get existing indexes
            cursor.execute(f"PRAGMA index_list({table})")
            indexes = cursor.fetchall()
            indexed_columns = set()
            for idx in indexes:
                idx_name = idx[1]
                cursor.execute(f"PRAGMA index_info({idx_name})")
                idx_cols = cursor.fetchall()
                for ic in idx_cols:
                    indexed_columns.add(ic[2])
            
            # Look for foreign key columns without indexes
            cursor.execute(f"PRAGMA foreign_key_list({table})")
            fks = cursor.fetchall()
            for fk in fks:
                fk_column = fk[3]  # from column
                if fk_column not in indexed_columns:
                    recommendations.append({
                        "database": db_path.name,
                        "table": table,
                        "type": "MISSING_FK_INDEX",
                        "column": fk_column,
                        "message": f"Foreign key column '{fk_column}' in '{table}' lacks index",
                        "estimated_impact": "HIGH"
                    })
            
            # Look for commonly queried columns (created_at, updated_at, tenant_id, status)
            common_query_cols = ["created_at", "updated_at", "tenant_id", "status", "id"]
            for col in common_query_cols:
                if col in column_names and col not in indexed_columns:
                    recommendations.append({
                        "database": db_path.name,
                        "table": table,
                        "type": "MISSING_COMMON_QUERY_INDEX",
                        "column": col,
                        "message": f"Common query column '{col}' in '{table}' lacks index",
                        "estimated_impact": "MEDIUM"
                    })
        
        conn.close()
    except Exception as e:
        print(f"Error analyzing {db_path}: {e}")
    
    return recommendations


def main() -> int:
    print("Running Database Index Advisor...")
    
    dbs = find_test_databases()
    print(f"Found {len(dbs)} test databases")
    
    all_recommendations = []
    for db in dbs:
        recs = analyze_sqlite_indexes(db)
        all_recommendations.extend(recs)
        print(f"  {db.name}: {len(recs)} recommendations")
    
    report = {
        "timestamp": datetime.now().isoformat(),
        "databases_analyzed": len(dbs),
        "recommendation_count": len(all_recommendations),
        "recommendations": all_recommendations
    }
    
    # Save report
    report_path = BACKEND_DIR / "database_index_report.json"
    with open(report_path, "w") as f:
        json.dump(report, f, indent=2)
    
    print(f"Database index report saved to: {report_path}")
    print(f"Total recommendations: {len(all_recommendations)}")
    print(json.dumps(report))
    
    return 0


if __name__ == "__main__":
    from datetime import datetime
    sys.exit(main())