import os
import sqlite3
from contextlib import closing
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

router = APIRouter()

# (审核阶段, 决定) -> (要求的当前状态, 审核后的状态)
REVIEW_TRANSITIONS = {
    (1, "approve"): ("ocr_done", "stage1_approved"),
    (1, "reject"): ("ocr_done", "stage1_rejected"),
    (2, "approve"): ("stage1_approved", "stage2_approved"),
    (2, "reject"): ("stage1_approved", "stage2_rejected"),
}


class ReviewRequest(BaseModel):
    stage: Literal[1, 2]
    decision: Literal["approve", "reject"]


@router.post("/api/cases/{case_id}/review")
def review_case(case_id: int, review: ReviewRequest):
    required, target = REVIEW_TRANSITIONS[(review.stage, review.decision)]
    db_path = os.environ.get("DATABASE_PATH", "applications.sqlite3")

    with closing(sqlite3.connect(db_path)) as db, db:
        # 项目目前在首次导入时建表。
        has_cases = db.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'cases'"
        ).fetchone()
        if has_cases is None:
            raise HTTPException(404, "Case not found")

        result = db.execute(
            "UPDATE cases SET status = ? WHERE id = ? AND status = ?",
            (target, case_id, required),
        )
        if result.rowcount == 0:
            row = db.execute(
                "SELECT status FROM cases WHERE id = ?", (case_id,)
            ).fetchone()
            if row is None:
                raise HTTPException(404, "Case not found")
            raise HTTPException(
                409,
                f"Stage {review.stage} requires {required}; current status is {row[0]}",
            )

    return {"id": case_id, "status": target}