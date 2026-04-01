# routes/billing_reports.py
from datetime import date, datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import JSONResponse
from sqlalchemy import func, cast, Date, extract
from sqlalchemy.orm import Session

from auth.auth import get_current_user, get_scope, QueryScope
from database.database import get_db
from models.models import Billing, Patient, User
from models.enums import BillingStatusEnum
from utils.logger import setup_logger

logger = setup_logger()
router = APIRouter()


@router.get("/api/billing/reports/summary", status_code=200)
async def billing_summary(
    scope: QueryScope = Depends(get_scope),
    db:    Session    = Depends(get_db),
    user:  User       = Depends(get_current_user),
):
    today       = date.today()
    month_start = today.replace(day=1)
    year_start  = today.replace(month=1, day=1)

    def _totals(start: date, end: Optional[date] = None):
        q = db.query(
            func.coalesce(func.sum(Billing.total_amount), 0).label("total"),
            func.coalesce(func.sum(Billing.paid_amount),  0).label("paid"),
        ).filter(
            Billing.hospital_id == scope.hospital_id,
            Billing.is_deleted  == False,
            cast(Billing.created_at, Date) >= start,
        )
        if end:
            q = q.filter(cast(Billing.created_at, Date) <= end)
        row   = q.first()
        total = float(row.total or 0)
        paid  = float(row.paid  or 0)
        return {
            "total":           total,
            "paid":            paid,
            "pending":         round(total - paid, 2),
            "collection_rate": round((paid / total * 100) if total else 0, 1),
        }

    pending_count = db.query(func.count(Billing.id)).filter(
        Billing.hospital_id == scope.hospital_id,
        Billing.status      == BillingStatusEnum.pending,
        Billing.is_deleted  == False,
    ).scalar() or 0

    overdue_count = db.query(func.count(Billing.id)).filter(
        Billing.hospital_id == scope.hospital_id,
        Billing.status      == BillingStatusEnum.pending,
        Billing.due_date    < datetime.now(timezone.utc),
        Billing.is_deleted  == False,
    ).scalar() or 0

    return JSONResponse({
        "today":         _totals(today, today),
        "this_month":    _totals(month_start),
        "this_year":     _totals(year_start),
        "pending_count": pending_count,
        "overdue_count": overdue_count,
    })


@router.get("/api/billing/reports/daily", status_code=200)
async def billing_daily(
    scope: QueryScope = Depends(get_scope),
    days:  int        = Query(30, ge=7, le=365),
    db:    Session    = Depends(get_db),
    user:  User       = Depends(get_current_user),
):
    since = date.today() - timedelta(days=days - 1)
    rows  = (
        db.query(
            cast(Billing.created_at, Date).label("day"),
            func.coalesce(func.sum(Billing.total_amount), 0).label("total"),
            func.coalesce(func.sum(Billing.paid_amount),  0).label("paid"),
            func.count(Billing.id).label("count"),
        )
        .filter(
            Billing.hospital_id == scope.hospital_id,
            Billing.is_deleted  == False,
            cast(Billing.created_at, Date) >= since,
        )
        .group_by(cast(Billing.created_at, Date))
        .order_by(cast(Billing.created_at, Date))
        .all()
    )
    data_map = {str(r.day): r for r in rows}
    result   = []
    for i in range(days):
        d   = str(since + timedelta(days=i))
        row = data_map.get(d)
        result.append({
            "date":  d,
            "total": float(row.total) if row else 0,
            "paid":  float(row.paid)  if row else 0,
            "count": row.count        if row else 0,
        })
    return JSONResponse({"result": result})


@router.get("/api/billing/reports/monthly", status_code=200)
async def billing_monthly(
    scope:  QueryScope = Depends(get_scope),
    months: int        = Query(12, ge=3, le=24),
    db:     Session    = Depends(get_db),
    user:   User       = Depends(get_current_user),
):
    rows = (
        db.query(
            extract("year",  Billing.created_at).label("year"),
            extract("month", Billing.created_at).label("month"),
            func.coalesce(func.sum(Billing.total_amount), 0).label("total"),
            func.coalesce(func.sum(Billing.paid_amount),  0).label("paid"),
            func.count(Billing.id).label("count"),
        )
        .filter(
            Billing.hospital_id == scope.hospital_id,
            Billing.is_deleted  == False,
        )
        .group_by("year", "month")
        .order_by("year", "month")
        .limit(months)
        .all()
    )
    import calendar
    result = [
        {
            "period": f"{int(r.year)}-{int(r.month):02d}",
            "label":  f"{calendar.month_abbr[int(r.month)]} {int(r.year)}",
            "total":  float(r.total),
            "paid":   float(r.paid),
            "count":  r.count,
        }
        for r in rows
    ]
    return JSONResponse({"result": result})


@router.get("/api/billing/reports/by-status", status_code=200)
async def billing_by_status(
    scope: QueryScope = Depends(get_scope),
    db:    Session    = Depends(get_db),
    user:  User       = Depends(get_current_user),
):
    rows = (
        db.query(
            Billing.status,
            func.count(Billing.id).label("count"),
            func.coalesce(func.sum(Billing.total_amount), 0).label("total"),
        )
        .filter(
            Billing.hospital_id == scope.hospital_id,
            Billing.is_deleted  == False,
        )
        .group_by(Billing.status)
        .all()
    )
    return JSONResponse({
        "result": [
            {"status": r.status.value, "count": r.count, "total": float(r.total)}
            for r in rows
        ]
    })


@router.get("/api/billing/reports/top-patients", status_code=200)
async def top_patients(
    scope: QueryScope = Depends(get_scope),
    limit: int        = Query(10, ge=5, le=50),
    db:    Session    = Depends(get_db),
    user:  User       = Depends(get_current_user),
):
    rows = (
        db.query(
            Patient.id,
            Patient.name,
            Patient.patient_code,
            func.count(Billing.id).label("visits"),
            func.coalesce(func.sum(Billing.total_amount), 0).label("total"),
            func.coalesce(func.sum(Billing.paid_amount),  0).label("paid"),
        )
        .join(Billing, Billing.patient_id == Patient.id)
        .filter(
            Billing.hospital_id == scope.hospital_id,
            Billing.is_deleted  == False,
            Patient.is_deleted  == False,
        )
        .group_by(Patient.id, Patient.name, Patient.patient_code)
        .order_by(func.sum(Billing.paid_amount).desc())
        .limit(limit)
        .all()
    )
    return JSONResponse({
        "result": [
            {
                "patient_id":   str(r.id),
                "patient_name": r.name,
                "patient_code": r.patient_code,
                "visits":       r.visits,
                "total":        float(r.total),
                "paid":         float(r.paid),
            }
            for r in rows
        ]
    })


billing_report_routes = router