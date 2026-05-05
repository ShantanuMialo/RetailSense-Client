"""
crud_apis_v1.py
---------------
Self-contained CRUD layer for every table in database_init.py.

Contains:
  - All DB communication functions (create / read / update / delete)
  - Flask Blueprint registered in web_api.py

URL pattern:  /crudtest/v1/<table_name>/<action>
"""

import logging
import datetime
from flask import Blueprint, request, jsonify
from sqlalchemy.orm import sessionmaker
from sqlalchemy import inspect

from database_init import (
    engine,
    Organizations, Stores, Devices, Camera, Zone,
    ZoneBehaviours, ZoneBehaviourAssignment,
    ZoneTags, ZoneTagAssignment,
    Events, PersonType, User, Role, UserRoleMapping,
    AccessLevel, Access,
    RegisteredUsers, RegisteredImages,
    FeedbackQuestions, FeedbackAnswers,
    CameraLogs,
)

# ─── Logger ───────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s | %(message)s",
)
logger = logging.getLogger("crud_apis_v1")

# ─── Blueprint ────────────────────────────────────────────────────────────────
crud_bp = Blueprint("crud_v1", __name__, url_prefix="/crudtest/v1")

# ─── DB Session ───────────────────────────────────────────────────────────────
Session = sessionmaker(bind=engine)


###############################################################################
#  SHARED UTILITIES
###############################################################################

def get_session():
    return Session()


def model_to_dict(obj):
    result = {}
    for col in inspect(obj).mapper.column_attrs:
        val = getattr(obj, col.key)
        if isinstance(val, (datetime.datetime, datetime.date, datetime.time)):
            val = val.isoformat()
        result[col.key] = val
    return result


def column_names(model):
    return {c.key for c in inspect(model).mapper.column_attrs}


def apply_filters(query, model, params: dict):
    valid_cols = column_names(model)
    for key, value in params.items():
        if key in valid_cols and value not in (None, ""):
            query = query.filter(getattr(model, key) == value)
    return query


def soft_delete_column(model):
    valid_cols = column_names(model)
    for candidate in ("is_deleted", "delete_flag", "delete_status"):
        if candidate in valid_cols:
            return candidate
    return None


def execute_delete(model, pk_col: str, record_id, delete_type: str):
    session = get_session()
    try:
        logger.info("[DELETE][%s] Received | pk_col=%s | record_id=%s | delete_type=%s",
                    model.__tablename__, pk_col, record_id, delete_type)

        obj = session.query(model).filter(getattr(model, pk_col) == record_id).first()

        if not obj:
            logger.warning("[DELETE][%s] Record not found | record_id=%s", model.__tablename__, record_id)
            return {"error": "Record not found"}, 404

        logger.info("[DELETE][%s] Record fetched | data=%s", model.__tablename__, model_to_dict(obj))

        if delete_type == "hard_delete":
            logger.info("[DELETE][%s] Performing hard delete | record_id=%s", model.__tablename__, record_id)
            session.delete(obj)
            session.commit()
            logger.info("[DELETE][%s] Hard delete successful | record_id=%s", model.__tablename__, record_id)
            return {"message": "Record permanently deleted"}, 200

        elif delete_type == "soft_delete":
            col = soft_delete_column(model)
            if col:
                new_val = 1 if col == "delete_status" else True
                logger.info("[DELETE][%s] Performing soft delete | column=%s | new_val=%s | record_id=%s",
                            model.__tablename__, col, new_val, record_id)
                setattr(obj, col, new_val)
                session.commit()
                logger.info("[DELETE][%s] Soft delete successful | record_id=%s", model.__tablename__, record_id)
                return {"message": f"Record soft-deleted via column '{col}'"}, 200
            else:
                logger.warning("[DELETE][%s] No soft-delete column found — no action taken | record_id=%s",
                               model.__tablename__, record_id)
                return {"message": "Table has no soft-delete column; no action taken"}, 200
        else:
            logger.warning("[DELETE][%s] Invalid delete_type='%s'", model.__tablename__, delete_type)
            return {"error": "delete_type must be 'soft_delete' or 'hard_delete'"}, 400

    except Exception as e:
        session.rollback()
        logger.exception("[DELETE][%s] Exception | record_id=%s | error=%s", model.__tablename__, record_id, e)
        return {"error": str(e)}, 500
    finally:
        session.close()


###############################################################################
#  1. ORGANIZATIONS
###############################################################################

# ── DB functions ──────────────────────────────────────────────────────────────

def db_create_organization(data: dict):
    session = get_session()
    try:
        logger.info("[CREATE][organizations] Received | data=%s", data)
        obj = Organizations(
            name=data.get("name"),
            created_by=data.get("created_by"),
            modified_by=data.get("modified_by"),
            is_deleted=data.get("is_deleted", False),
        )
        session.add(obj)
        session.commit()
        session.refresh(obj)
        result = model_to_dict(obj)
        logger.info("[CREATE][organizations] Success | id=%s", obj.id)
        return result, 201
    except Exception as e:
        session.rollback()
        logger.exception("[CREATE][organizations] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_read_organizations(params: dict):
    session = get_session()
    try:
        logger.info("[READ][organizations] Received | filters=%s", params)
        query = session.query(Organizations)
        query = apply_filters(query, Organizations, params)
        results = query.all()
        logger.info("[READ][organizations] Records found=%d", len(results))
        return [model_to_dict(r) for r in results], 200
    except Exception as e:
        logger.exception("[READ][organizations] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_update_organization(record_id: int, data: dict):
    session = get_session()
    try:
        logger.info("[UPDATE][organizations] Received | record_id=%s | data=%s", record_id, data)
        obj = session.query(Organizations).filter(Organizations.id == record_id).first()
        if not obj:
            logger.warning("[UPDATE][organizations] Record not found | id=%s", record_id)
            return {"error": "Record not found"}, 404
        for field in ["name", "modified_by", "is_deleted"]:
            if field in data:
                logger.info("[UPDATE][organizations] Field=%s | old=%s | new=%s", field, getattr(obj, field), data[field])
                setattr(obj, field, data[field])
        obj.modified_at = datetime.datetime.now()
        session.commit()
        session.refresh(obj)
        logger.info("[UPDATE][organizations] Success | id=%s", record_id)
        return model_to_dict(obj), 200
    except Exception as e:
        session.rollback()
        logger.exception("[UPDATE][organizations] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_delete_organization(record_id: int, delete_type: str):
    logger.info("[DELETE][organizations] Received | record_id=%s | delete_type=%s", record_id, delete_type)
    return execute_delete(Organizations, "id", record_id, delete_type)


# ── Routes ────────────────────────────────────────────────────────────────────

@crud_bp.route("/organizations/create", methods=["POST"])
def create_organization():
    data = request.get_json(silent=True) or {}
    logger.info("[ROUTE][organizations] POST /create | payload=%s", data)
    result, status = db_create_organization(data)
    return jsonify(result), status


@crud_bp.route("/organizations/read", methods=["GET"])
def read_organizations():
    params = request.args.to_dict()
    logger.info("[ROUTE][organizations] GET /read | query_params=%s", params)
    result, status = db_read_organizations(params)
    return jsonify(result), status


@crud_bp.route("/organizations/update/<int:record_id>", methods=["PUT"])
def update_organization(record_id):
    data = request.get_json(silent=True) or {}
    logger.info("[ROUTE][organizations] PUT /update/%s | payload=%s", record_id, data)
    result, status = db_update_organization(record_id, data)
    return jsonify(result), status


@crud_bp.route("/organizations/delete/<int:record_id>", methods=["DELETE"])
def delete_organization(record_id):
    delete_type = request.args.get("delete_type", "")
    logger.info("[ROUTE][organizations] DELETE /delete/%s | delete_type=%s", record_id, delete_type)
    result, status = db_delete_organization(record_id, delete_type)
    return jsonify(result), status


###############################################################################
#  2. STORES
###############################################################################

def db_create_store(data: dict):
    session = get_session()
    try:
        logger.info("[CREATE][stores] Received | data=%s", data)
        obj = Stores(
            name=data.get("name"),
            organization_id=data.get("organization_id"),
            created_by=data.get("created_by"),
            modified_by=data.get("modified_by"),
            is_deleted=data.get("is_deleted", False),
        )
        session.add(obj)
        session.commit()
        session.refresh(obj)
        result = model_to_dict(obj)
        logger.info("[CREATE][stores] Success | id=%s", obj.id)
        return result, 201
    except Exception as e:
        session.rollback()
        logger.exception("[CREATE][stores] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_read_stores(params: dict):
    session = get_session()
    try:
        logger.info("[READ][stores] Received | filters=%s", params)
        query = session.query(Stores)
        query = apply_filters(query, Stores, params)
        results = query.all()
        logger.info("[READ][stores] Records found=%d", len(results))
        return [model_to_dict(r) for r in results], 200
    except Exception as e:
        logger.exception("[READ][stores] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_update_store(record_id: int, data: dict):
    session = get_session()
    try:
        logger.info("[UPDATE][stores] Received | record_id=%s | data=%s", record_id, data)
        obj = session.query(Stores).filter(Stores.id == record_id).first()
        if not obj:
            logger.warning("[UPDATE][stores] Record not found | id=%s", record_id)
            return {"error": "Record not found"}, 404
        for field in ["name", "organization_id", "modified_by", "is_deleted"]:
            if field in data:
                logger.info("[UPDATE][stores] Field=%s | old=%s | new=%s", field, getattr(obj, field), data[field])
                setattr(obj, field, data[field])
        obj.modified_at = datetime.datetime.now()
        session.commit()
        session.refresh(obj)
        logger.info("[UPDATE][stores] Success | id=%s", record_id)
        return model_to_dict(obj), 200
    except Exception as e:
        session.rollback()
        logger.exception("[UPDATE][stores] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_delete_store(record_id: int, delete_type: str):
    logger.info("[DELETE][stores] Received | record_id=%s | delete_type=%s", record_id, delete_type)
    return execute_delete(Stores, "id", record_id, delete_type)


@crud_bp.route("/stores/create", methods=["POST"])
def create_store():
    data = request.get_json(silent=True) or {}
    logger.info("[ROUTE][stores] POST /create | payload=%s", data)
    result, status = db_create_store(data)
    return jsonify(result), status


@crud_bp.route("/stores/read", methods=["GET"])
def read_stores():
    params = request.args.to_dict()
    logger.info("[ROUTE][stores] GET /read | query_params=%s", params)
    result, status = db_read_stores(params)
    return jsonify(result), status


@crud_bp.route("/stores/update/<int:record_id>", methods=["PUT"])
def update_store(record_id):
    data = request.get_json(silent=True) or {}
    logger.info("[ROUTE][stores] PUT /update/%s | payload=%s", record_id, data)
    result, status = db_update_store(record_id, data)
    return jsonify(result), status


@crud_bp.route("/stores/delete/<int:record_id>", methods=["DELETE"])
def delete_store(record_id):
    delete_type = request.args.get("delete_type", "")
    logger.info("[ROUTE][stores] DELETE /delete/%s | delete_type=%s", record_id, delete_type)
    result, status = db_delete_store(record_id, delete_type)
    return jsonify(result), status


###############################################################################
#  3. DEVICES
###############################################################################

def db_create_device(data: dict):
    session = get_session()
    try:
        logger.info("[CREATE][devices] Received | data=%s", data)
        obj = Devices(
            name=data.get("name"),
            ip_address=data.get("ip_address"),
            store_id=data.get("store_id"),
            status=data.get("status", True),
            created_by=data.get("created_by"),
            modified_by=data.get("modified_by"),
            is_deleted=data.get("is_deleted", False),
        )
        session.add(obj)
        session.commit()
        session.refresh(obj)
        result = model_to_dict(obj)
        logger.info("[CREATE][devices] Success | id=%s", obj.id)
        return result, 201
    except Exception as e:
        session.rollback()
        logger.exception("[CREATE][devices] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_read_devices(params: dict):
    session = get_session()
    try:
        logger.info("[READ][devices] Received | filters=%s", params)
        query = session.query(Devices)
        query = apply_filters(query, Devices, params)
        results = query.all()
        logger.info("[READ][devices] Records found=%d", len(results))
        return [model_to_dict(r) for r in results], 200
    except Exception as e:
        logger.exception("[READ][devices] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_update_device(record_id: int, data: dict):
    session = get_session()
    try:
        logger.info("[UPDATE][devices] Received | record_id=%s | data=%s", record_id, data)
        obj = session.query(Devices).filter(Devices.id == record_id).first()
        if not obj:
            logger.warning("[UPDATE][devices] Record not found | id=%s", record_id)
            return {"error": "Record not found"}, 404
        for field in ["name", "ip_address", "store_id", "status", "modified_by", "is_deleted"]:
            if field in data:
                logger.info("[UPDATE][devices] Field=%s | old=%s | new=%s", field, getattr(obj, field), data[field])
                setattr(obj, field, data[field])
        obj.modified_at = datetime.datetime.now()
        session.commit()
        session.refresh(obj)
        logger.info("[UPDATE][devices] Success | id=%s", record_id)
        return model_to_dict(obj), 200
    except Exception as e:
        session.rollback()
        logger.exception("[UPDATE][devices] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_delete_device(record_id: int, delete_type: str):
    logger.info("[DELETE][devices] Received | record_id=%s | delete_type=%s", record_id, delete_type)
    return execute_delete(Devices, "id", record_id, delete_type)


@crud_bp.route("/devices/create", methods=["POST"])
def create_device():
    data = request.get_json(silent=True) or {}
    logger.info("[ROUTE][devices] POST /create | payload=%s", data)
    result, status = db_create_device(data)
    return jsonify(result), status


@crud_bp.route("/devices/read", methods=["GET"])
def read_devices():
    params = request.args.to_dict()
    logger.info("[ROUTE][devices] GET /read | query_params=%s", params)
    result, status = db_read_devices(params)
    return jsonify(result), status


@crud_bp.route("/devices/update/<int:record_id>", methods=["PUT"])
def update_device(record_id):
    data = request.get_json(silent=True) or {}
    logger.info("[ROUTE][devices] PUT /update/%s | payload=%s", record_id, data)
    result, status = db_update_device(record_id, data)
    return jsonify(result), status


@crud_bp.route("/devices/delete/<int:record_id>", methods=["DELETE"])
def delete_device(record_id):
    delete_type = request.args.get("delete_type", "")
    logger.info("[ROUTE][devices] DELETE /delete/%s | delete_type=%s", record_id, delete_type)
    result, status = db_delete_device(record_id, delete_type)
    return jsonify(result), status


###############################################################################
#  4. CAMERA
###############################################################################

def db_create_camera(data: dict):
    session = get_session()
    try:
        logger.info("[CREATE][camera] Received | data=%s", data)
        obj = Camera(
            name=data.get("name"),
            ip_address=data.get("ip_address"),
            device_id=data.get("device_id"),
            rtsp_url=data.get("rtsp_url"),
            store_id=data.get("store_id"),
            created_by=data.get("created_by"),
            modified_by=data.get("modified_by"),
            is_deleted=data.get("is_deleted", False),
            current_camera_status=data.get("current_camera_status"),
        )
        session.add(obj)
        session.commit()
        session.refresh(obj)
        result = model_to_dict(obj)
        logger.info("[CREATE][camera] Success | id=%s", obj.id)
        return result, 201
    except Exception as e:
        session.rollback()
        logger.exception("[CREATE][camera] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_read_cameras(params: dict):
    session = get_session()
    try:
        logger.info("[READ][camera] Received | filters=%s", params)
        query = session.query(Camera)
        query = apply_filters(query, Camera, params)
        results = query.all()
        logger.info("[READ][camera] Records found=%d", len(results))
        return [model_to_dict(r) for r in results], 200
    except Exception as e:
        logger.exception("[READ][camera] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_update_camera(record_id: int, data: dict):
    session = get_session()
    try:
        logger.info("[UPDATE][camera] Received | record_id=%s | data=%s", record_id, data)
        obj = session.query(Camera).filter(Camera.id == record_id).first()
        if not obj:
            logger.warning("[UPDATE][camera] Record not found | id=%s", record_id)
            return {"error": "Record not found"}, 404
        for field in ["name", "ip_address", "device_id", "rtsp_url", "store_id",
                      "modified_by", "is_deleted", "current_camera_status"]:
            if field in data:
                logger.info("[UPDATE][camera] Field=%s | old=%s | new=%s", field, getattr(obj, field), data[field])
                setattr(obj, field, data[field])
        obj.modified_at = datetime.datetime.now()
        session.commit()
        session.refresh(obj)
        logger.info("[UPDATE][camera] Success | id=%s", record_id)
        return model_to_dict(obj), 200
    except Exception as e:
        session.rollback()
        logger.exception("[UPDATE][camera] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_delete_camera(record_id: int, delete_type: str):
    logger.info("[DELETE][camera] Received | record_id=%s | delete_type=%s", record_id, delete_type)
    return execute_delete(Camera, "id", record_id, delete_type)


@crud_bp.route("/camera/create", methods=["POST"])
def create_camera():
    data = request.get_json(silent=True) or {}
    logger.info("[ROUTE][camera] POST /create | payload=%s", data)
    result, status = db_create_camera(data)
    return jsonify(result), status


@crud_bp.route("/camera/read", methods=["GET"])
def read_cameras():
    params = request.args.to_dict()
    logger.info("[ROUTE][camera] GET /read | query_params=%s", params)
    result, status = db_read_cameras(params)
    return jsonify(result), status


@crud_bp.route("/camera/update/<int:record_id>", methods=["PUT"])
def update_camera(record_id):
    data = request.get_json(silent=True) or {}
    logger.info("[ROUTE][camera] PUT /update/%s | payload=%s", record_id, data)
    result, status = db_update_camera(record_id, data)
    return jsonify(result), status


@crud_bp.route("/camera/delete/<int:record_id>", methods=["DELETE"])
def delete_camera(record_id):
    delete_type = request.args.get("delete_type", "")
    logger.info("[ROUTE][camera] DELETE /delete/%s | delete_type=%s", record_id, delete_type)
    result, status = db_delete_camera(record_id, delete_type)
    return jsonify(result), status


###############################################################################
#  5. ZONE
###############################################################################

def db_create_zone(data: dict):
    session = get_session()
    try:
        logger.info("[CREATE][zone] Received | data=%s", data)
        obj = Zone(
            name=data.get("name"),
            roi=data.get("roi"),
            camera_id=data.get("camera_id"),
            created_by=data.get("created_by"),
            modified_by=data.get("modified_by"),
            is_deleted=data.get("is_deleted", False),
        )
        session.add(obj)
        session.commit()
        session.refresh(obj)
        result = model_to_dict(obj)
        logger.info("[CREATE][zone] Success | id=%s", obj.id)
        return result, 201
    except Exception as e:
        session.rollback()
        logger.exception("[CREATE][zone] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_read_zones(params: dict):
    session = get_session()
    try:
        logger.info("[READ][zone] Received | filters=%s", params)
        query = session.query(Zone)
        query = apply_filters(query, Zone, params)
        results = query.all()
        logger.info("[READ][zone] Records found=%d", len(results))
        return [model_to_dict(r) for r in results], 200
    except Exception as e:
        logger.exception("[READ][zone] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_update_zone(record_id: int, data: dict):
    session = get_session()
    try:
        logger.info("[UPDATE][zone] Received | record_id=%s | data=%s", record_id, data)
        obj = session.query(Zone).filter(Zone.id == record_id).first()
        if not obj:
            logger.warning("[UPDATE][zone] Record not found | id=%s", record_id)
            return {"error": "Record not found"}, 404
        for field in ["name", "roi", "camera_id", "modified_by", "is_deleted"]:
            if field in data:
                logger.info("[UPDATE][zone] Field=%s | old=%s | new=%s", field, getattr(obj, field), data[field])
                setattr(obj, field, data[field])
        obj.modified_at = datetime.datetime.now()
        session.commit()
        session.refresh(obj)
        logger.info("[UPDATE][zone] Success | id=%s", record_id)
        return model_to_dict(obj), 200
    except Exception as e:
        session.rollback()
        logger.exception("[UPDATE][zone] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_delete_zone(record_id: int, delete_type: str):
    logger.info("[DELETE][zone] Received | record_id=%s | delete_type=%s", record_id, delete_type)
    return execute_delete(Zone, "id", record_id, delete_type)


@crud_bp.route("/zone/create", methods=["POST"])
def create_zone():
    data = request.get_json(silent=True) or {}
    logger.info("[ROUTE][zone] POST /create | payload=%s", data)
    result, status = db_create_zone(data)
    return jsonify(result), status


@crud_bp.route("/zone/read", methods=["GET"])
def read_zones():
    params = request.args.to_dict()
    logger.info("[ROUTE][zone] GET /read | query_params=%s", params)
    result, status = db_read_zones(params)
    return jsonify(result), status


@crud_bp.route("/zone/update/<int:record_id>", methods=["PUT"])
def update_zone(record_id):
    data = request.get_json(silent=True) or {}
    logger.info("[ROUTE][zone] PUT /update/%s | payload=%s", record_id, data)
    result, status = db_update_zone(record_id, data)
    return jsonify(result), status


@crud_bp.route("/zone/delete/<int:record_id>", methods=["DELETE"])
def delete_zone(record_id):
    delete_type = request.args.get("delete_type", "")
    logger.info("[ROUTE][zone] DELETE /delete/%s | delete_type=%s", record_id, delete_type)
    result, status = db_delete_zone(record_id, delete_type)
    return jsonify(result), status


###############################################################################
#  6. ZONE_BEHAVIOURS
###############################################################################

def db_create_zone_behaviour(data: dict):
    session = get_session()
    try:
        logger.info("[CREATE][zone_behaviours] Received | data=%s", data)
        obj = ZoneBehaviours(
            name=data.get("name"),
            code=data.get("code"),
        )
        session.add(obj)
        session.commit()
        session.refresh(obj)
        result = model_to_dict(obj)
        logger.info("[CREATE][zone_behaviours] Success | id=%s", obj.id)
        return result, 201
    except Exception as e:
        session.rollback()
        logger.exception("[CREATE][zone_behaviours] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_read_zone_behaviours(params: dict):
    session = get_session()
    try:
        logger.info("[READ][zone_behaviours] Received | filters=%s", params)
        query = session.query(ZoneBehaviours)
        query = apply_filters(query, ZoneBehaviours, params)
        results = query.all()
        logger.info("[READ][zone_behaviours] Records found=%d", len(results))
        return [model_to_dict(r) for r in results], 200
    except Exception as e:
        logger.exception("[READ][zone_behaviours] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_update_zone_behaviour(record_id: int, data: dict):
    session = get_session()
    try:
        logger.info("[UPDATE][zone_behaviours] Received | record_id=%s | data=%s", record_id, data)
        obj = session.query(ZoneBehaviours).filter(ZoneBehaviours.id == record_id).first()
        if not obj:
            logger.warning("[UPDATE][zone_behaviours] Record not found | id=%s", record_id)
            return {"error": "Record not found"}, 404
        for field in ["name", "code"]:
            if field in data:
                logger.info("[UPDATE][zone_behaviours] Field=%s | old=%s | new=%s", field, getattr(obj, field), data[field])
                setattr(obj, field, data[field])
        session.commit()
        session.refresh(obj)
        logger.info("[UPDATE][zone_behaviours] Success | id=%s", record_id)
        return model_to_dict(obj), 200
    except Exception as e:
        session.rollback()
        logger.exception("[UPDATE][zone_behaviours] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_delete_zone_behaviour(record_id: int, delete_type: str):
    logger.info("[DELETE][zone_behaviours] Received | record_id=%s | delete_type=%s", record_id, delete_type)
    # ZoneBehaviours has no soft-delete column — hard_delete will work, soft_delete is no-op
    return execute_delete(ZoneBehaviours, "id", record_id, delete_type)


@crud_bp.route("/zone_behaviours/create", methods=["POST"])
def create_zone_behaviour():
    data = request.get_json(silent=True) or {}
    logger.info("[ROUTE][zone_behaviours] POST /create | payload=%s", data)
    result, status = db_create_zone_behaviour(data)
    return jsonify(result), status


@crud_bp.route("/zone_behaviours/read", methods=["GET"])
def read_zone_behaviours():
    params = request.args.to_dict()
    logger.info("[ROUTE][zone_behaviours] GET /read | query_params=%s", params)
    result, status = db_read_zone_behaviours(params)
    return jsonify(result), status


@crud_bp.route("/zone_behaviours/update/<int:record_id>", methods=["PUT"])
def update_zone_behaviour(record_id):
    data = request.get_json(silent=True) or {}
    logger.info("[ROUTE][zone_behaviours] PUT /update/%s | payload=%s", record_id, data)
    result, status = db_update_zone_behaviour(record_id, data)
    return jsonify(result), status


@crud_bp.route("/zone_behaviours/delete/<int:record_id>", methods=["DELETE"])
def delete_zone_behaviour(record_id):
    delete_type = request.args.get("delete_type", "")
    logger.info("[ROUTE][zone_behaviours] DELETE /delete/%s | delete_type=%s", record_id, delete_type)
    result, status = db_delete_zone_behaviour(record_id, delete_type)
    return jsonify(result), status


###############################################################################
#  7. ZONE_BEHAVIOUR_ASSIGNMENT
###############################################################################

def db_create_zone_behaviour_assignment(data: dict):
    session = get_session()
    try:
        logger.info("[CREATE][zone_behaviour_assignment] Received | data=%s", data)
        obj = ZoneBehaviourAssignment(
            zone_id=data.get("zone_id"),
            behaviour_id=data.get("behaviour_id"),
            config=data.get("config"),
            created_by=data.get("created_by"),
            modified_by=data.get("modified_by"),
            is_deleted=data.get("is_deleted", False),
        )
        session.add(obj)
        session.commit()
        session.refresh(obj)
        result = model_to_dict(obj)
        logger.info("[CREATE][zone_behaviour_assignment] Success | id=%s", obj.id)
        return result, 201
    except Exception as e:
        session.rollback()
        logger.exception("[CREATE][zone_behaviour_assignment] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_read_zone_behaviour_assignments(params: dict):
    session = get_session()
    try:
        logger.info("[READ][zone_behaviour_assignment] Received | filters=%s", params)
        query = session.query(ZoneBehaviourAssignment)
        query = apply_filters(query, ZoneBehaviourAssignment, params)
        results = query.all()
        logger.info("[READ][zone_behaviour_assignment] Records found=%d", len(results))
        return [model_to_dict(r) for r in results], 200
    except Exception as e:
        logger.exception("[READ][zone_behaviour_assignment] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_update_zone_behaviour_assignment(record_id: int, data: dict):
    session = get_session()
    try:
        logger.info("[UPDATE][zone_behaviour_assignment] Received | record_id=%s | data=%s", record_id, data)
        obj = session.query(ZoneBehaviourAssignment).filter(ZoneBehaviourAssignment.id == record_id).first()
        if not obj:
            logger.warning("[UPDATE][zone_behaviour_assignment] Record not found | id=%s", record_id)
            return {"error": "Record not found"}, 404
        for field in ["zone_id", "behaviour_id", "config", "modified_by", "is_deleted"]:
            if field in data:
                logger.info("[UPDATE][zone_behaviour_assignment] Field=%s | old=%s | new=%s", field, getattr(obj, field), data[field])
                setattr(obj, field, data[field])
        obj.modified_at = datetime.datetime.now()
        session.commit()
        session.refresh(obj)
        logger.info("[UPDATE][zone_behaviour_assignment] Success | id=%s", record_id)
        return model_to_dict(obj), 200
    except Exception as e:
        session.rollback()
        logger.exception("[UPDATE][zone_behaviour_assignment] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_delete_zone_behaviour_assignment(record_id: int, delete_type: str):
    logger.info("[DELETE][zone_behaviour_assignment] Received | record_id=%s | delete_type=%s", record_id, delete_type)
    return execute_delete(ZoneBehaviourAssignment, "id", record_id, delete_type)


@crud_bp.route("/zone_behaviour_assignment/create", methods=["POST"])
def create_zone_behaviour_assignment():
    data = request.get_json(silent=True) or {}
    logger.info("[ROUTE][zone_behaviour_assignment] POST /create | payload=%s", data)
    result, status = db_create_zone_behaviour_assignment(data)
    return jsonify(result), status


@crud_bp.route("/zone_behaviour_assignment/read", methods=["GET"])
def read_zone_behaviour_assignments():
    params = request.args.to_dict()
    logger.info("[ROUTE][zone_behaviour_assignment] GET /read | query_params=%s", params)
    result, status = db_read_zone_behaviour_assignments(params)
    return jsonify(result), status


@crud_bp.route("/zone_behaviour_assignment/update/<int:record_id>", methods=["PUT"])
def update_zone_behaviour_assignment(record_id):
    data = request.get_json(silent=True) or {}
    logger.info("[ROUTE][zone_behaviour_assignment] PUT /update/%s | payload=%s", record_id, data)
    result, status = db_update_zone_behaviour_assignment(record_id, data)
    return jsonify(result), status


@crud_bp.route("/zone_behaviour_assignment/delete/<int:record_id>", methods=["DELETE"])
def delete_zone_behaviour_assignment(record_id):
    delete_type = request.args.get("delete_type", "")
    logger.info("[ROUTE][zone_behaviour_assignment] DELETE /delete/%s | delete_type=%s", record_id, delete_type)
    result, status = db_delete_zone_behaviour_assignment(record_id, delete_type)
    return jsonify(result), status


###############################################################################
#  8. ZONE_TAGS
###############################################################################

def db_create_zone_tag(data: dict):
    session = get_session()
    try:
        logger.info("[CREATE][zone_tags] Received | data=%s", data)
        obj = ZoneTags(name=data.get("name"))
        session.add(obj)
        session.commit()
        session.refresh(obj)
        result = model_to_dict(obj)
        logger.info("[CREATE][zone_tags] Success | id=%s", obj.id)
        return result, 201
    except Exception as e:
        session.rollback()
        logger.exception("[CREATE][zone_tags] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_read_zone_tags(params: dict):
    session = get_session()
    try:
        logger.info("[READ][zone_tags] Received | filters=%s", params)
        query = session.query(ZoneTags)
        query = apply_filters(query, ZoneTags, params)
        results = query.all()
        logger.info("[READ][zone_tags] Records found=%d", len(results))
        return [model_to_dict(r) for r in results], 200
    except Exception as e:
        logger.exception("[READ][zone_tags] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_update_zone_tag(record_id: int, data: dict):
    session = get_session()
    try:
        logger.info("[UPDATE][zone_tags] Received | record_id=%s | data=%s", record_id, data)
        obj = session.query(ZoneTags).filter(ZoneTags.id == record_id).first()
        if not obj:
            logger.warning("[UPDATE][zone_tags] Record not found | id=%s", record_id)
            return {"error": "Record not found"}, 404
        if "name" in data:
            logger.info("[UPDATE][zone_tags] Field=name | old=%s | new=%s", obj.name, data["name"])
            obj.name = data["name"]
        session.commit()
        session.refresh(obj)
        logger.info("[UPDATE][zone_tags] Success | id=%s", record_id)
        return model_to_dict(obj), 200
    except Exception as e:
        session.rollback()
        logger.exception("[UPDATE][zone_tags] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_delete_zone_tag(record_id: int, delete_type: str):
    logger.info("[DELETE][zone_tags] Received | record_id=%s | delete_type=%s", record_id, delete_type)
    return execute_delete(ZoneTags, "id", record_id, delete_type)


@crud_bp.route("/zone_tags/create", methods=["POST"])
def create_zone_tag():
    data = request.get_json(silent=True) or {}
    logger.info("[ROUTE][zone_tags] POST /create | payload=%s", data)
    result, status = db_create_zone_tag(data)
    return jsonify(result), status


@crud_bp.route("/zone_tags/read", methods=["GET"])
def read_zone_tags():
    params = request.args.to_dict()
    logger.info("[ROUTE][zone_tags] GET /read | query_params=%s", params)
    result, status = db_read_zone_tags(params)
    return jsonify(result), status


@crud_bp.route("/zone_tags/update/<int:record_id>", methods=["PUT"])
def update_zone_tag(record_id):
    data = request.get_json(silent=True) or {}
    logger.info("[ROUTE][zone_tags] PUT /update/%s | payload=%s", record_id, data)
    result, status = db_update_zone_tag(record_id, data)
    return jsonify(result), status


@crud_bp.route("/zone_tags/delete/<int:record_id>", methods=["DELETE"])
def delete_zone_tag(record_id):
    delete_type = request.args.get("delete_type", "")
    logger.info("[ROUTE][zone_tags] DELETE /delete/%s | delete_type=%s", record_id, delete_type)
    result, status = db_delete_zone_tag(record_id, delete_type)
    return jsonify(result), status


###############################################################################
#  9. ZONE_TAG_ASSIGNMENT
###############################################################################

def db_create_zone_tag_assignment(data: dict):
    session = get_session()
    try:
        logger.info("[CREATE][zone_tag_assignment] Received | data=%s", data)
        obj = ZoneTagAssignment(
            zone_id=data.get("zone_id"),
            tag_id=data.get("tag_id"),
            created_by=data.get("created_by"),
            modified_by=data.get("modified_by"),
            is_deleted=data.get("is_deleted", False),
        )
        session.add(obj)
        session.commit()
        session.refresh(obj)
        result = model_to_dict(obj)
        logger.info("[CREATE][zone_tag_assignment] Success | id=%s", obj.id)
        return result, 201
    except Exception as e:
        session.rollback()
        logger.exception("[CREATE][zone_tag_assignment] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_read_zone_tag_assignments(params: dict):
    session = get_session()
    try:
        logger.info("[READ][zone_tag_assignment] Received | filters=%s", params)
        query = session.query(ZoneTagAssignment)
        query = apply_filters(query, ZoneTagAssignment, params)
        results = query.all()
        logger.info("[READ][zone_tag_assignment] Records found=%d", len(results))
        return [model_to_dict(r) for r in results], 200
    except Exception as e:
        logger.exception("[READ][zone_tag_assignment] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_update_zone_tag_assignment(record_id: int, data: dict):
    session = get_session()
    try:
        logger.info("[UPDATE][zone_tag_assignment] Received | record_id=%s | data=%s", record_id, data)
        obj = session.query(ZoneTagAssignment).filter(ZoneTagAssignment.id == record_id).first()
        if not obj:
            logger.warning("[UPDATE][zone_tag_assignment] Record not found | id=%s", record_id)
            return {"error": "Record not found"}, 404
        for field in ["zone_id", "tag_id", "modified_by", "is_deleted"]:
            if field in data:
                logger.info("[UPDATE][zone_tag_assignment] Field=%s | old=%s | new=%s", field, getattr(obj, field), data[field])
                setattr(obj, field, data[field])
        obj.modified_at = datetime.datetime.now()
        session.commit()
        session.refresh(obj)
        logger.info("[UPDATE][zone_tag_assignment] Success | id=%s", record_id)
        return model_to_dict(obj), 200
    except Exception as e:
        session.rollback()
        logger.exception("[UPDATE][zone_tag_assignment] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_delete_zone_tag_assignment(record_id: int, delete_type: str):
    logger.info("[DELETE][zone_tag_assignment] Received | record_id=%s | delete_type=%s", record_id, delete_type)
    return execute_delete(ZoneTagAssignment, "id", record_id, delete_type)


@crud_bp.route("/zone_tag_assignment/create", methods=["POST"])
def create_zone_tag_assignment():
    data = request.get_json(silent=True) or {}
    logger.info("[ROUTE][zone_tag_assignment] POST /create | payload=%s", data)
    result, status = db_create_zone_tag_assignment(data)
    return jsonify(result), status


@crud_bp.route("/zone_tag_assignment/read", methods=["GET"])
def read_zone_tag_assignments():
    params = request.args.to_dict()
    logger.info("[ROUTE][zone_tag_assignment] GET /read | query_params=%s", params)
    result, status = db_read_zone_tag_assignments(params)
    return jsonify(result), status


@crud_bp.route("/zone_tag_assignment/update/<int:record_id>", methods=["PUT"])
def update_zone_tag_assignment(record_id):
    data = request.get_json(silent=True) or {}
    logger.info("[ROUTE][zone_tag_assignment] PUT /update/%s | payload=%s", record_id, data)
    result, status = db_update_zone_tag_assignment(record_id, data)
    return jsonify(result), status


@crud_bp.route("/zone_tag_assignment/delete/<int:record_id>", methods=["DELETE"])
def delete_zone_tag_assignment(record_id):
    delete_type = request.args.get("delete_type", "")
    logger.info("[ROUTE][zone_tag_assignment] DELETE /delete/%s | delete_type=%s", record_id, delete_type)
    result, status = db_delete_zone_tag_assignment(record_id, delete_type)
    return jsonify(result), status


###############################################################################
#  10. EVENTS
###############################################################################

def db_create_event(data: dict):
    session = get_session()
    try:
        logger.info("[CREATE][events] Received | data=%s", data)
        obj = Events(
            zone_id=data.get("zone_id"),
            store_id=data.get("store_id"),
            camera_id=data.get("camera_id"),
            behaviour_id=data.get("behaviour_id"),
            track_id=data.get("track_id"),
            event_type=data.get("event_type"),
            event_date=data.get("event_date"),
            event_time=data.get("event_time"),
            image_paths=data.get("image_paths"),
            event_metadata=data.get("event_metadata"),
            reference_no=data.get("reference_no"),
            name=data.get("name"),
            code=data.get("code"),
            description=data.get("description"),
            created_by=data.get("created_by"),
            modified_by=data.get("modified_by"),
            is_deleted=data.get("is_deleted", False),
        )
        session.add(obj)
        session.commit()
        session.refresh(obj)
        result = model_to_dict(obj)
        logger.info("[CREATE][events] Success | id=%s", obj.id)
        return result, 201
    except Exception as e:
        session.rollback()
        logger.exception("[CREATE][events] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_read_events(params: dict):
    session = get_session()
    try:
        logger.info("[READ][events] Received | filters=%s", params)
        query = session.query(Events)
        query = apply_filters(query, Events, params)
        results = query.all()
        logger.info("[READ][events] Records found=%d", len(results))
        return [model_to_dict(r) for r in results], 200
    except Exception as e:
        logger.exception("[READ][events] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_update_event(record_id: int, data: dict):
    session = get_session()
    try:
        logger.info("[UPDATE][events] Received | record_id=%s | data=%s", record_id, data)
        obj = session.query(Events).filter(Events.id == record_id).first()
        if not obj:
            logger.warning("[UPDATE][events] Record not found | id=%s", record_id)
            return {"error": "Record not found"}, 404
        for field in ["zone_id", "store_id", "camera_id", "behaviour_id", "track_id",
                      "event_type", "event_date", "event_time", "image_paths",
                      "event_metadata", "reference_no", "name", "code",
                      "description", "modified_by", "is_deleted"]:
            if field in data:
                logger.info("[UPDATE][events] Field=%s | old=%s | new=%s", field, getattr(obj, field), data[field])
                setattr(obj, field, data[field])
        obj.modified_at = datetime.datetime.now()
        session.commit()
        session.refresh(obj)
        logger.info("[UPDATE][events] Success | id=%s", record_id)
        return model_to_dict(obj), 200
    except Exception as e:
        session.rollback()
        logger.exception("[UPDATE][events] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_delete_event(record_id: int, delete_type: str):
    logger.info("[DELETE][events] Received | record_id=%s | delete_type=%s", record_id, delete_type)
    return execute_delete(Events, "id", record_id, delete_type)


@crud_bp.route("/events/create", methods=["POST"])
def create_event():
    data = request.get_json(silent=True) or {}
    logger.info("[ROUTE][events] POST /create | payload=%s", data)
    result, status = db_create_event(data)
    return jsonify(result), status


@crud_bp.route("/events/read", methods=["GET"])
def read_events():
    params = request.args.to_dict()
    logger.info("[ROUTE][events] GET /read | query_params=%s", params)
    result, status = db_read_events(params)
    return jsonify(result), status


@crud_bp.route("/events/update/<int:record_id>", methods=["PUT"])
def update_event(record_id):
    data = request.get_json(silent=True) or {}
    logger.info("[ROUTE][events] PUT /update/%s | payload=%s", record_id, data)
    result, status = db_update_event(record_id, data)
    return jsonify(result), status


@crud_bp.route("/events/delete/<int:record_id>", methods=["DELETE"])
def delete_event(record_id):
    delete_type = request.args.get("delete_type", "")
    logger.info("[ROUTE][events] DELETE /delete/%s | delete_type=%s", record_id, delete_type)
    result, status = db_delete_event(record_id, delete_type)
    return jsonify(result), status


###############################################################################
#  11. PERSON_TYPE
###############################################################################

def db_create_person_type(data: dict):
    session = get_session()
    try:
        logger.info("[CREATE][person_type] Received | data=%s", data)
        obj = PersonType(
            person_type_name=data.get("person_type_name"),
            embedding=data.get("embedding"),
            image_path=data.get("image_path"),
        )
        session.add(obj)
        session.commit()
        session.refresh(obj)
        result = model_to_dict(obj)
        logger.info("[CREATE][person_type] Success | id=%s", obj.id)
        return result, 201
    except Exception as e:
        session.rollback()
        logger.exception("[CREATE][person_type] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_read_person_types(params: dict):
    session = get_session()
    try:
        logger.info("[READ][person_type] Received | filters=%s", params)
        query = session.query(PersonType)
        query = apply_filters(query, PersonType, params)
        results = query.all()
        logger.info("[READ][person_type] Records found=%d", len(results))
        return [model_to_dict(r) for r in results], 200
    except Exception as e:
        logger.exception("[READ][person_type] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_update_person_type(record_id: int, data: dict):
    session = get_session()
    try:
        logger.info("[UPDATE][person_type] Received | record_id=%s | data=%s", record_id, data)
        obj = session.query(PersonType).filter(PersonType.id == record_id).first()
        if not obj:
            logger.warning("[UPDATE][person_type] Record not found | id=%s", record_id)
            return {"error": "Record not found"}, 404
        for field in ["person_type_name", "embedding", "image_path"]:
            if field in data:
                logger.info("[UPDATE][person_type] Field=%s | old=%s | new=%s", field, getattr(obj, field), data[field])
                setattr(obj, field, data[field])
        session.commit()
        session.refresh(obj)
        logger.info("[UPDATE][person_type] Success | id=%s", record_id)
        return model_to_dict(obj), 200
    except Exception as e:
        session.rollback()
        logger.exception("[UPDATE][person_type] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_delete_person_type(record_id: int, delete_type: str):
    logger.info("[DELETE][person_type] Received | record_id=%s | delete_type=%s", record_id, delete_type)
    return execute_delete(PersonType, "id", record_id, delete_type)


@crud_bp.route("/person_type/create", methods=["POST"])
def create_person_type():
    data = request.get_json(silent=True) or {}
    logger.info("[ROUTE][person_type] POST /create | payload=%s", data)
    result, status = db_create_person_type(data)
    return jsonify(result), status


@crud_bp.route("/person_type/read", methods=["GET"])
def read_person_types():
    params = request.args.to_dict()
    logger.info("[ROUTE][person_type] GET /read | query_params=%s", params)
    result, status = db_read_person_types(params)
    return jsonify(result), status


@crud_bp.route("/person_type/update/<int:record_id>", methods=["PUT"])
def update_person_type(record_id):
    data = request.get_json(silent=True) or {}
    logger.info("[ROUTE][person_type] PUT /update/%s | payload=%s", record_id, data)
    result, status = db_update_person_type(record_id, data)
    return jsonify(result), status


@crud_bp.route("/person_type/delete/<int:record_id>", methods=["DELETE"])
def delete_person_type(record_id):
    delete_type = request.args.get("delete_type", "")
    logger.info("[ROUTE][person_type] DELETE /delete/%s | delete_type=%s", record_id, delete_type)
    result, status = db_delete_person_type(record_id, delete_type)
    return jsonify(result), status


###############################################################################
#  12. USER
###############################################################################

def db_create_user(data: dict):
    session = get_session()
    try:
        logger.info("[CREATE][user] Received | data=%s", {k: v for k, v in data.items() if k != "password"})
        obj = User(
            username=data.get("username"),
            password=data.get("password"),
            name=data.get("name"),
            designation=data.get("designation"),
            session_time=data.get("session_time"),
            last_login=data.get("last_login"),
            user_dashboard=data.get("user_dashboard"),
        )
        session.add(obj)
        session.commit()
        session.refresh(obj)
        result = model_to_dict(obj)
        result.pop("password", None)
        logger.info("[CREATE][user] Success | user_id=%s", obj.user_id)
        return result, 201
    except Exception as e:
        session.rollback()
        logger.exception("[CREATE][user] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_read_users(params: dict):
    session = get_session()
    try:
        logger.info("[READ][user] Received | filters=%s", params)
        query = session.query(User)
        query = apply_filters(query, User, params)
        results = query.all()
        logger.info("[READ][user] Records found=%d", len(results))
        out = [model_to_dict(r) for r in results]
        for row in out:
            row.pop("password", None)
        return out, 200
    except Exception as e:
        logger.exception("[READ][user] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_update_user(record_id: int, data: dict):
    session = get_session()
    try:
        logger.info("[UPDATE][user] Received | user_id=%s | data=%s", record_id, {k: v for k, v in data.items() if k != "password"})
        obj = session.query(User).filter(User.user_id == record_id).first()
        if not obj:
            logger.warning("[UPDATE][user] Record not found | user_id=%s", record_id)
            return {"error": "Record not found"}, 404
        for field in ["username", "password", "name", "designation",
                      "session_time", "last_login", "user_dashboard"]:
            if field in data:
                logger.info("[UPDATE][user] Field=%s updated", field)
                setattr(obj, field, data[field])
        session.commit()
        session.refresh(obj)
        result = model_to_dict(obj)
        result.pop("password", None)
        logger.info("[UPDATE][user] Success | user_id=%s", record_id)
        return result, 200
    except Exception as e:
        session.rollback()
        logger.exception("[UPDATE][user] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_delete_user(record_id: int, delete_type: str):
    logger.info("[DELETE][user] Received | user_id=%s | delete_type=%s", record_id, delete_type)
    return execute_delete(User, "user_id", record_id, delete_type)


@crud_bp.route("/user/create", methods=["POST"])
def create_user():
    data = request.get_json(silent=True) or {}
    logger.info("[ROUTE][user] POST /create | payload(no pwd)=%s", {k: v for k, v in data.items() if k != "password"})
    result, status = db_create_user(data)
    return jsonify(result), status


@crud_bp.route("/user/read", methods=["GET"])
def read_users():
    params = request.args.to_dict()
    logger.info("[ROUTE][user] GET /read | query_params=%s", params)
    result, status = db_read_users(params)
    return jsonify(result), status


@crud_bp.route("/user/update/<int:record_id>", methods=["PUT"])
def update_user(record_id):
    data = request.get_json(silent=True) or {}
    logger.info("[ROUTE][user] PUT /update/%s", record_id)
    result, status = db_update_user(record_id, data)
    return jsonify(result), status


@crud_bp.route("/user/delete/<int:record_id>", methods=["DELETE"])
def delete_user(record_id):
    delete_type = request.args.get("delete_type", "")
    logger.info("[ROUTE][user] DELETE /delete/%s | delete_type=%s", record_id, delete_type)
    result, status = db_delete_user(record_id, delete_type)
    return jsonify(result), status


###############################################################################
#  13. ROLE
###############################################################################

def db_create_role(data: dict):
    session = get_session()
    try:
        logger.info("[CREATE][role] Received | data=%s", data)
        obj = Role(role_name=data.get("role_name", "Super Admin"))
        session.add(obj)
        session.commit()
        session.refresh(obj)
        result = model_to_dict(obj)
        logger.info("[CREATE][role] Success | role_id=%s", obj.role_id)
        return result, 201
    except Exception as e:
        session.rollback()
        logger.exception("[CREATE][role] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_read_roles(params: dict):
    session = get_session()
    try:
        logger.info("[READ][role] Received | filters=%s", params)
        query = session.query(Role)
        query = apply_filters(query, Role, params)
        results = query.all()
        logger.info("[READ][role] Records found=%d", len(results))
        return [model_to_dict(r) for r in results], 200
    except Exception as e:
        logger.exception("[READ][role] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_update_role(record_id: int, data: dict):
    session = get_session()
    try:
        logger.info("[UPDATE][role] Received | role_id=%s | data=%s", record_id, data)
        obj = session.query(Role).filter(Role.role_id == record_id).first()
        if not obj:
            logger.warning("[UPDATE][role] Record not found | role_id=%s", record_id)
            return {"error": "Record not found"}, 404
        if "role_name" in data:
            logger.info("[UPDATE][role] Field=role_name | old=%s | new=%s", obj.role_name, data["role_name"])
            obj.role_name = data["role_name"]
        session.commit()
        session.refresh(obj)
        logger.info("[UPDATE][role] Success | role_id=%s", record_id)
        return model_to_dict(obj), 200
    except Exception as e:
        session.rollback()
        logger.exception("[UPDATE][role] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_delete_role(record_id: int, delete_type: str):
    logger.info("[DELETE][role] Received | role_id=%s | delete_type=%s", record_id, delete_type)
    return execute_delete(Role, "role_id", record_id, delete_type)


@crud_bp.route("/role/create", methods=["POST"])
def create_role():
    data = request.get_json(silent=True) or {}
    logger.info("[ROUTE][role] POST /create | payload=%s", data)
    result, status = db_create_role(data)
    return jsonify(result), status


@crud_bp.route("/role/read", methods=["GET"])
def read_roles():
    params = request.args.to_dict()
    logger.info("[ROUTE][role] GET /read | query_params=%s", params)
    result, status = db_read_roles(params)
    return jsonify(result), status


@crud_bp.route("/role/update/<int:record_id>", methods=["PUT"])
def update_role(record_id):
    data = request.get_json(silent=True) or {}
    logger.info("[ROUTE][role] PUT /update/%s | payload=%s", record_id, data)
    result, status = db_update_role(record_id, data)
    return jsonify(result), status


@crud_bp.route("/role/delete/<int:record_id>", methods=["DELETE"])
def delete_role(record_id):
    delete_type = request.args.get("delete_type", "")
    logger.info("[ROUTE][role] DELETE /delete/%s | delete_type=%s", record_id, delete_type)
    result, status = db_delete_role(record_id, delete_type)
    return jsonify(result), status


###############################################################################
#  14. USER_ROLE_MAPPING
###############################################################################

def db_create_user_role_mapping(data: dict):
    session = get_session()
    try:
        logger.info("[CREATE][user_role_mapping] Received | data=%s", data)
        obj = UserRoleMapping(
            user_id=data.get("user_id"),
            role_id=data.get("role_id"),
        )
        session.add(obj)
        session.commit()
        session.refresh(obj)
        result = model_to_dict(obj)
        logger.info("[CREATE][user_role_mapping] Success | id=%s", obj.user_role_mapping_id)
        return result, 201
    except Exception as e:
        session.rollback()
        logger.exception("[CREATE][user_role_mapping] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_read_user_role_mappings(params: dict):
    session = get_session()
    try:
        logger.info("[READ][user_role_mapping] Received | filters=%s", params)
        query = session.query(UserRoleMapping)
        query = apply_filters(query, UserRoleMapping, params)
        results = query.all()
        logger.info("[READ][user_role_mapping] Records found=%d", len(results))
        return [model_to_dict(r) for r in results], 200
    except Exception as e:
        logger.exception("[READ][user_role_mapping] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_update_user_role_mapping(record_id: int, data: dict):
    session = get_session()
    try:
        logger.info("[UPDATE][user_role_mapping] Received | record_id=%s | data=%s", record_id, data)
        obj = session.query(UserRoleMapping).filter(UserRoleMapping.user_role_mapping_id == record_id).first()
        if not obj:
            logger.warning("[UPDATE][user_role_mapping] Record not found | id=%s", record_id)
            return {"error": "Record not found"}, 404
        for field in ["user_id", "role_id"]:
            if field in data:
                logger.info("[UPDATE][user_role_mapping] Field=%s | old=%s | new=%s", field, getattr(obj, field), data[field])
                setattr(obj, field, data[field])
        session.commit()
        session.refresh(obj)
        logger.info("[UPDATE][user_role_mapping] Success | id=%s", record_id)
        return model_to_dict(obj), 200
    except Exception as e:
        session.rollback()
        logger.exception("[UPDATE][user_role_mapping] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_delete_user_role_mapping(record_id: int, delete_type: str):
    logger.info("[DELETE][user_role_mapping] Received | record_id=%s | delete_type=%s", record_id, delete_type)
    return execute_delete(UserRoleMapping, "user_role_mapping_id", record_id, delete_type)


@crud_bp.route("/user_role_mapping/create", methods=["POST"])
def create_user_role_mapping():
    data = request.get_json(silent=True) or {}
    logger.info("[ROUTE][user_role_mapping] POST /create | payload=%s", data)
    result, status = db_create_user_role_mapping(data)
    return jsonify(result), status


@crud_bp.route("/user_role_mapping/read", methods=["GET"])
def read_user_role_mappings():
    params = request.args.to_dict()
    logger.info("[ROUTE][user_role_mapping] GET /read | query_params=%s", params)
    result, status = db_read_user_role_mappings(params)
    return jsonify(result), status


@crud_bp.route("/user_role_mapping/update/<int:record_id>", methods=["PUT"])
def update_user_role_mapping(record_id):
    data = request.get_json(silent=True) or {}
    logger.info("[ROUTE][user_role_mapping] PUT /update/%s | payload=%s", record_id, data)
    result, status = db_update_user_role_mapping(record_id, data)
    return jsonify(result), status


@crud_bp.route("/user_role_mapping/delete/<int:record_id>", methods=["DELETE"])
def delete_user_role_mapping(record_id):
    delete_type = request.args.get("delete_type", "")
    logger.info("[ROUTE][user_role_mapping] DELETE /delete/%s | delete_type=%s", record_id, delete_type)
    result, status = db_delete_user_role_mapping(record_id, delete_type)
    return jsonify(result), status


###############################################################################
#  15. ACCESS_LEVEL
###############################################################################

def db_create_access_level(data: dict):
    session = get_session()
    try:
        logger.info("[CREATE][access_level] Received | data=%s", data)
        obj = AccessLevel(access_level_name=data.get("access_level_name"))
        session.add(obj)
        session.commit()
        session.refresh(obj)
        result = model_to_dict(obj)
        logger.info("[CREATE][access_level] Success | id=%s", obj.access_level_id)
        return result, 201
    except Exception as e:
        session.rollback()
        logger.exception("[CREATE][access_level] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_read_access_levels(params: dict):
    session = get_session()
    try:
        logger.info("[READ][access_level] Received | filters=%s", params)
        query = session.query(AccessLevel)
        query = apply_filters(query, AccessLevel, params)
        results = query.all()
        logger.info("[READ][access_level] Records found=%d", len(results))
        return [model_to_dict(r) for r in results], 200
    except Exception as e:
        logger.exception("[READ][access_level] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_update_access_level(record_id: int, data: dict):
    session = get_session()
    try:
        logger.info("[UPDATE][access_level] Received | record_id=%s | data=%s", record_id, data)
        obj = session.query(AccessLevel).filter(AccessLevel.access_level_id == record_id).first()
        if not obj:
            logger.warning("[UPDATE][access_level] Record not found | id=%s", record_id)
            return {"error": "Record not found"}, 404
        if "access_level_name" in data:
            logger.info("[UPDATE][access_level] Field=access_level_name | old=%s | new=%s", obj.access_level_name, data["access_level_name"])
            obj.access_level_name = data["access_level_name"]
        session.commit()
        session.refresh(obj)
        logger.info("[UPDATE][access_level] Success | id=%s", record_id)
        return model_to_dict(obj), 200
    except Exception as e:
        session.rollback()
        logger.exception("[UPDATE][access_level] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_delete_access_level(record_id: int, delete_type: str):
    logger.info("[DELETE][access_level] Received | record_id=%s | delete_type=%s", record_id, delete_type)
    return execute_delete(AccessLevel, "access_level_id", record_id, delete_type)


@crud_bp.route("/access_level/create", methods=["POST"])
def create_access_level():
    data = request.get_json(silent=True) or {}
    logger.info("[ROUTE][access_level] POST /create | payload=%s", data)
    result, status = db_create_access_level(data)
    return jsonify(result), status


@crud_bp.route("/access_level/read", methods=["GET"])
def read_access_levels():
    params = request.args.to_dict()
    logger.info("[ROUTE][access_level] GET /read | query_params=%s", params)
    result, status = db_read_access_levels(params)
    return jsonify(result), status


@crud_bp.route("/access_level/update/<int:record_id>", methods=["PUT"])
def update_access_level(record_id):
    data = request.get_json(silent=True) or {}
    logger.info("[ROUTE][access_level] PUT /update/%s | payload=%s", record_id, data)
    result, status = db_update_access_level(record_id, data)
    return jsonify(result), status


@crud_bp.route("/access_level/delete/<int:record_id>", methods=["DELETE"])
def delete_access_level(record_id):
    delete_type = request.args.get("delete_type", "")
    logger.info("[ROUTE][access_level] DELETE /delete/%s | delete_type=%s", record_id, delete_type)
    result, status = db_delete_access_level(record_id, delete_type)
    return jsonify(result), status


###############################################################################
#  16. ACCESS
###############################################################################

def db_create_access(data: dict):
    session = get_session()
    try:
        logger.info("[CREATE][access] Received | data=%s", data)
        obj = Access(
            role_id=data.get("role_id"),
            organization_id=data.get("organization_id"),
            store_id=data.get("store_id"),
            access_level=data.get("access_level"),
            permission=data.get("permission"),
        )
        session.add(obj)
        session.commit()
        session.refresh(obj)
        result = model_to_dict(obj)
        logger.info("[CREATE][access] Success | access_id=%s", obj.access_id)
        return result, 201
    except Exception as e:
        session.rollback()
        logger.exception("[CREATE][access] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_read_access(params: dict):
    session = get_session()
    try:
        logger.info("[READ][access] Received | filters=%s", params)
        query = session.query(Access)
        query = apply_filters(query, Access, params)
        results = query.all()
        logger.info("[READ][access] Records found=%d", len(results))
        return [model_to_dict(r) for r in results], 200
    except Exception as e:
        logger.exception("[READ][access] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_update_access(record_id: int, data: dict):
    session = get_session()
    try:
        logger.info("[UPDATE][access] Received | access_id=%s | data=%s", record_id, data)
        obj = session.query(Access).filter(Access.access_id == record_id).first()
        if not obj:
            logger.warning("[UPDATE][access] Record not found | access_id=%s", record_id)
            return {"error": "Record not found"}, 404
        for field in ["role_id", "organization_id", "store_id", "access_level", "permission"]:
            if field in data:
                logger.info("[UPDATE][access] Field=%s | old=%s | new=%s", field, getattr(obj, field), data[field])
                setattr(obj, field, data[field])
        session.commit()
        session.refresh(obj)
        logger.info("[UPDATE][access] Success | access_id=%s", record_id)
        return model_to_dict(obj), 200
    except Exception as e:
        session.rollback()
        logger.exception("[UPDATE][access] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_delete_access(record_id: int, delete_type: str):
    logger.info("[DELETE][access] Received | access_id=%s | delete_type=%s", record_id, delete_type)
    return execute_delete(Access, "access_id", record_id, delete_type)


@crud_bp.route("/access/create", methods=["POST"])
def create_access():
    data = request.get_json(silent=True) or {}
    logger.info("[ROUTE][access] POST /create | payload=%s", data)
    result, status = db_create_access(data)
    return jsonify(result), status


@crud_bp.route("/access/read", methods=["GET"])
def read_access():
    params = request.args.to_dict()
    logger.info("[ROUTE][access] GET /read | query_params=%s", params)
    result, status = db_read_access(params)
    return jsonify(result), status


@crud_bp.route("/access/update/<int:record_id>", methods=["PUT"])
def update_access(record_id):
    data = request.get_json(silent=True) or {}
    logger.info("[ROUTE][access] PUT /update/%s | payload=%s", record_id, data)
    result, status = db_update_access(record_id, data)
    return jsonify(result), status


@crud_bp.route("/access/delete/<int:record_id>", methods=["DELETE"])
def delete_access(record_id):
    delete_type = request.args.get("delete_type", "")
    logger.info("[ROUTE][access] DELETE /delete/%s | delete_type=%s", record_id, delete_type)
    result, status = db_delete_access(record_id, delete_type)
    return jsonify(result), status


###############################################################################
#  17. REGISTERED_USERS
###############################################################################

def db_create_registered_user(data: dict):
    session = get_session()
    try:
        logger.info("[CREATE][registered_users] Received | data=%s", data)
        obj = RegisteredUsers(
            employee_id=data.get("employee_id"),
            name=data.get("name"),
            mobile=data.get("mobile"),
            email=data.get("email"),
            blacklist=data.get("blacklist", False),
            delete_status=data.get("delete_status", 0),
            created_time=data.get("created_time", datetime.datetime.now()),
            last_updated_time=data.get("last_updated_time", datetime.datetime.now()),
            store_id=data.get("store_id"),
        )
        session.add(obj)
        session.commit()
        session.refresh(obj)
        result = model_to_dict(obj)
        logger.info("[CREATE][registered_users] Success | register_id=%s", obj.register_id)
        return result, 201
    except Exception as e:
        session.rollback()
        logger.exception("[CREATE][registered_users] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_read_registered_users(params: dict):
    session = get_session()
    try:
        logger.info("[READ][registered_users] Received | filters=%s", params)
        query = session.query(RegisteredUsers)
        query = apply_filters(query, RegisteredUsers, params)
        results = query.all()
        logger.info("[READ][registered_users] Records found=%d", len(results))
        return [model_to_dict(r) for r in results], 200
    except Exception as e:
        logger.exception("[READ][registered_users] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_update_registered_user(record_id: int, data: dict):
    session = get_session()
    try:
        logger.info("[UPDATE][registered_users] Received | register_id=%s | data=%s", record_id, data)
        obj = session.query(RegisteredUsers).filter(RegisteredUsers.register_id == record_id).first()
        if not obj:
            logger.warning("[UPDATE][registered_users] Record not found | register_id=%s", record_id)
            return {"error": "Record not found"}, 404
        for field in ["employee_id", "name", "mobile", "email", "blacklist",
                      "delete_status", "last_updated_time", "store_id"]:
            if field in data:
                logger.info("[UPDATE][registered_users] Field=%s | old=%s | new=%s", field, getattr(obj, field), data[field])
                setattr(obj, field, data[field])
        obj.last_updated_time = datetime.datetime.now()
        session.commit()
        session.refresh(obj)
        logger.info("[UPDATE][registered_users] Success | register_id=%s", record_id)
        return model_to_dict(obj), 200
    except Exception as e:
        session.rollback()
        logger.exception("[UPDATE][registered_users] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_delete_registered_user(record_id: int, delete_type: str):
    logger.info("[DELETE][registered_users] Received | register_id=%s | delete_type=%s", record_id, delete_type)
    return execute_delete(RegisteredUsers, "register_id", record_id, delete_type)


@crud_bp.route("/registered_users/create", methods=["POST"])
def create_registered_user():
    data = request.get_json(silent=True) or {}
    logger.info("[ROUTE][registered_users] POST /create | payload=%s", data)
    result, status = db_create_registered_user(data)
    return jsonify(result), status


@crud_bp.route("/registered_users/read", methods=["GET"])
def read_registered_users():
    params = request.args.to_dict()
    logger.info("[ROUTE][registered_users] GET /read | query_params=%s", params)
    result, status = db_read_registered_users(params)
    return jsonify(result), status


@crud_bp.route("/registered_users/update/<int:record_id>", methods=["PUT"])
def update_registered_user(record_id):
    data = request.get_json(silent=True) or {}
    logger.info("[ROUTE][registered_users] PUT /update/%s | payload=%s", record_id, data)
    result, status = db_update_registered_user(record_id, data)
    return jsonify(result), status


@crud_bp.route("/registered_users/delete/<int:record_id>", methods=["DELETE"])
def delete_registered_user(record_id):
    delete_type = request.args.get("delete_type", "")
    logger.info("[ROUTE][registered_users] DELETE /delete/%s | delete_type=%s", record_id, delete_type)
    result, status = db_delete_registered_user(record_id, delete_type)
    return jsonify(result), status


###############################################################################
#  18. REGISTERED_IMAGES
###############################################################################

def db_create_registered_image(data: dict):
    session = get_session()
    try:
        logger.info("[CREATE][registered_images] Received | data=%s", data)
        obj = RegisteredImages(
            register_id=data.get("register_id"),
            image_path=data.get("image_path"),
        )
        session.add(obj)
        session.commit()
        session.refresh(obj)
        result = model_to_dict(obj)
        logger.info("[CREATE][registered_images] Success | image_id=%s", obj.image_id)
        return result, 201
    except Exception as e:
        session.rollback()
        logger.exception("[CREATE][registered_images] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_read_registered_images(params: dict):
    session = get_session()
    try:
        logger.info("[READ][registered_images] Received | filters=%s", params)
        query = session.query(RegisteredImages)
        query = apply_filters(query, RegisteredImages, params)
        results = query.all()
        logger.info("[READ][registered_images] Records found=%d", len(results))
        return [model_to_dict(r) for r in results], 200
    except Exception as e:
        logger.exception("[READ][registered_images] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_update_registered_image(record_id: int, data: dict):
    session = get_session()
    try:
        logger.info("[UPDATE][registered_images] Received | image_id=%s | data=%s", record_id, data)
        obj = session.query(RegisteredImages).filter(RegisteredImages.image_id == record_id).first()
        if not obj:
            logger.warning("[UPDATE][registered_images] Record not found | image_id=%s", record_id)
            return {"error": "Record not found"}, 404
        for field in ["register_id", "image_path"]:
            if field in data:
                logger.info("[UPDATE][registered_images] Field=%s | old=%s | new=%s", field, getattr(obj, field), data[field])
                setattr(obj, field, data[field])
        session.commit()
        session.refresh(obj)
        logger.info("[UPDATE][registered_images] Success | image_id=%s", record_id)
        return model_to_dict(obj), 200
    except Exception as e:
        session.rollback()
        logger.exception("[UPDATE][registered_images] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_delete_registered_image(record_id: int, delete_type: str):
    logger.info("[DELETE][registered_images] Received | image_id=%s | delete_type=%s", record_id, delete_type)
    return execute_delete(RegisteredImages, "image_id", record_id, delete_type)


@crud_bp.route("/registered_images/create", methods=["POST"])
def create_registered_image():
    data = request.get_json(silent=True) or {}
    logger.info("[ROUTE][registered_images] POST /create | payload=%s", data)
    result, status = db_create_registered_image(data)
    return jsonify(result), status


@crud_bp.route("/registered_images/read", methods=["GET"])
def read_registered_images():
    params = request.args.to_dict()
    logger.info("[ROUTE][registered_images] GET /read | query_params=%s", params)
    result, status = db_read_registered_images(params)
    return jsonify(result), status


@crud_bp.route("/registered_images/update/<int:record_id>", methods=["PUT"])
def update_registered_image(record_id):
    data = request.get_json(silent=True) or {}
    logger.info("[ROUTE][registered_images] PUT /update/%s | payload=%s", record_id, data)
    result, status = db_update_registered_image(record_id, data)
    return jsonify(result), status


@crud_bp.route("/registered_images/delete/<int:record_id>", methods=["DELETE"])
def delete_registered_image(record_id):
    delete_type = request.args.get("delete_type", "")
    logger.info("[ROUTE][registered_images] DELETE /delete/%s | delete_type=%s", record_id, delete_type)
    result, status = db_delete_registered_image(record_id, delete_type)
    return jsonify(result), status


###############################################################################
#  19. FEEDBACK_QUESTIONS
###############################################################################

def db_create_feedback_question(data: dict):
    session = get_session()
    try:
        logger.info("[CREATE][feedback_questions] Received | data=%s", data)
        obj = FeedbackQuestions(
            rating_id=data.get("rating_id"),
            question=data.get("question"),
        )
        session.add(obj)
        session.commit()
        session.refresh(obj)
        result = model_to_dict(obj)
        logger.info("[CREATE][feedback_questions] Success | id=%s", obj.id)
        return result, 201
    except Exception as e:
        session.rollback()
        logger.exception("[CREATE][feedback_questions] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_read_feedback_questions(params: dict):
    session = get_session()
    try:
        logger.info("[READ][feedback_questions] Received | filters=%s", params)
        query = session.query(FeedbackQuestions)
        query = apply_filters(query, FeedbackQuestions, params)
        results = query.all()
        logger.info("[READ][feedback_questions] Records found=%d", len(results))
        return [model_to_dict(r) for r in results], 200
    except Exception as e:
        logger.exception("[READ][feedback_questions] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_update_feedback_question(record_id: int, data: dict):
    session = get_session()
    try:
        logger.info("[UPDATE][feedback_questions] Received | id=%s | data=%s", record_id, data)
        obj = session.query(FeedbackQuestions).filter(FeedbackQuestions.id == record_id).first()
        if not obj:
            logger.warning("[UPDATE][feedback_questions] Record not found | id=%s", record_id)
            return {"error": "Record not found"}, 404
        for field in ["rating_id", "question"]:
            if field in data:
                logger.info("[UPDATE][feedback_questions] Field=%s | old=%s | new=%s", field, getattr(obj, field), data[field])
                setattr(obj, field, data[field])
        session.commit()
        session.refresh(obj)
        logger.info("[UPDATE][feedback_questions] Success | id=%s", record_id)
        return model_to_dict(obj), 200
    except Exception as e:
        session.rollback()
        logger.exception("[UPDATE][feedback_questions] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_delete_feedback_question(record_id: int, delete_type: str):
    logger.info("[DELETE][feedback_questions] Received | id=%s | delete_type=%s", record_id, delete_type)
    return execute_delete(FeedbackQuestions, "id", record_id, delete_type)


@crud_bp.route("/feedback_questions/create", methods=["POST"])
def create_feedback_question():
    data = request.get_json(silent=True) or {}
    logger.info("[ROUTE][feedback_questions] POST /create | payload=%s", data)
    result, status = db_create_feedback_question(data)
    return jsonify(result), status


@crud_bp.route("/feedback_questions/read", methods=["GET"])
def read_feedback_questions():
    params = request.args.to_dict()
    logger.info("[ROUTE][feedback_questions] GET /read | query_params=%s", params)
    result, status = db_read_feedback_questions(params)
    return jsonify(result), status


@crud_bp.route("/feedback_questions/update/<int:record_id>", methods=["PUT"])
def update_feedback_question(record_id):
    data = request.get_json(silent=True) or {}
    logger.info("[ROUTE][feedback_questions] PUT /update/%s | payload=%s", record_id, data)
    result, status = db_update_feedback_question(record_id, data)
    return jsonify(result), status


@crud_bp.route("/feedback_questions/delete/<int:record_id>", methods=["DELETE"])
def delete_feedback_question(record_id):
    delete_type = request.args.get("delete_type", "")
    logger.info("[ROUTE][feedback_questions] DELETE /delete/%s | delete_type=%s", record_id, delete_type)
    result, status = db_delete_feedback_question(record_id, delete_type)
    return jsonify(result), status


###############################################################################
#  20. FEEDBACK_ANSWERS
###############################################################################

def db_create_feedback_answer(data: dict):
    session = get_session()
    try:
        logger.info("[CREATE][feedback_answers] Received | data=%s", data)
        obj = FeedbackAnswers(
            store_id=data.get("store_id"),
            rating_id=data.get("rating_id"),
            question_ids=data.get("question_ids"),
            timestamp=data.get("timestamp", datetime.datetime.now()),
            is_open_feedback=data.get("is_open_feedback", False),
            customer_feedback=data.get("customer_feedback"),
            customer_feedback_summary=data.get("customer_feedback_summary"),
            customer_feedback_sentiment=data.get("customer_feedback_sentiment"),
            audio_filename=data.get("audio_filename"),
            is_processed=data.get("is_processed", False),
        )
        session.add(obj)
        session.commit()
        session.refresh(obj)
        result = model_to_dict(obj)
        logger.info("[CREATE][feedback_answers] Success | id=%s", obj.id)
        return result, 201
    except Exception as e:
        session.rollback()
        logger.exception("[CREATE][feedback_answers] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_read_feedback_answers(params: dict):
    session = get_session()
    try:
        logger.info("[READ][feedback_answers] Received | filters=%s", params)
        query = session.query(FeedbackAnswers)
        query = apply_filters(query, FeedbackAnswers, params)
        results = query.all()
        logger.info("[READ][feedback_answers] Records found=%d", len(results))
        return [model_to_dict(r) for r in results], 200
    except Exception as e:
        logger.exception("[READ][feedback_answers] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_update_feedback_answer(record_id: int, data: dict):
    session = get_session()
    try:
        logger.info("[UPDATE][feedback_answers] Received | id=%s | data=%s", record_id, data)
        obj = session.query(FeedbackAnswers).filter(FeedbackAnswers.id == record_id).first()
        if not obj:
            logger.warning("[UPDATE][feedback_answers] Record not found | id=%s", record_id)
            return {"error": "Record not found"}, 404
        for field in ["store_id", "rating_id", "question_ids", "timestamp",
                      "is_open_feedback", "customer_feedback", "customer_feedback_summary",
                      "customer_feedback_sentiment", "audio_filename", "is_processed"]:
            if field in data:
                logger.info("[UPDATE][feedback_answers] Field=%s | old=%s | new=%s", field, getattr(obj, field), data[field])
                setattr(obj, field, data[field])
        session.commit()
        session.refresh(obj)
        logger.info("[UPDATE][feedback_answers] Success | id=%s", record_id)
        return model_to_dict(obj), 200
    except Exception as e:
        session.rollback()
        logger.exception("[UPDATE][feedback_answers] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_delete_feedback_answer(record_id: int, delete_type: str):
    logger.info("[DELETE][feedback_answers] Received | id=%s | delete_type=%s", record_id, delete_type)
    return execute_delete(FeedbackAnswers, "id", record_id, delete_type)


@crud_bp.route("/feedback_answers/create", methods=["POST"])
def create_feedback_answer():
    data = request.get_json(silent=True) or {}
    logger.info("[ROUTE][feedback_answers] POST /create | payload=%s", data)
    result, status = db_create_feedback_answer(data)
    return jsonify(result), status


@crud_bp.route("/feedback_answers/read", methods=["GET"])
def read_feedback_answers():
    params = request.args.to_dict()
    logger.info("[ROUTE][feedback_answers] GET /read | query_params=%s", params)
    result, status = db_read_feedback_answers(params)
    return jsonify(result), status


@crud_bp.route("/feedback_answers/update/<int:record_id>", methods=["PUT"])
def update_feedback_answer(record_id):
    data = request.get_json(silent=True) or {}
    logger.info("[ROUTE][feedback_answers] PUT /update/%s | payload=%s", record_id, data)
    result, status = db_update_feedback_answer(record_id, data)
    return jsonify(result), status


@crud_bp.route("/feedback_answers/delete/<int:record_id>", methods=["DELETE"])
def delete_feedback_answer(record_id):
    delete_type = request.args.get("delete_type", "")
    logger.info("[ROUTE][feedback_answers] DELETE /delete/%s | delete_type=%s", record_id, delete_type)
    result, status = db_delete_feedback_answer(record_id, delete_type)
    return jsonify(result), status


###############################################################################
#  21. CAMERA_LOGS
###############################################################################

def db_create_camera_log(data: dict):
    session = get_session()
    try:
        logger.info("[CREATE][camera_logs] Received | data=%s", data)
        obj = CameraLogs(
            camera_id=data.get("camera_id"),
            store_id=data.get("store_id"),
            offline_timestamp=data.get("offline_timestamp"),
            online_timestamp=data.get("online_timestamp"),
            duration=data.get("duration"),
            camera_status=data.get("camera_status"),
        )
        session.add(obj)
        session.commit()
        session.refresh(obj)
        result = model_to_dict(obj)
        logger.info("[CREATE][camera_logs] Success | id=%s", obj.id)
        return result, 201
    except Exception as e:
        session.rollback()
        logger.exception("[CREATE][camera_logs] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_read_camera_logs(params: dict):
    session = get_session()
    try:
        logger.info("[READ][camera_logs] Received | filters=%s", params)
        query = session.query(CameraLogs)
        query = apply_filters(query, CameraLogs, params)
        results = query.all()
        logger.info("[READ][camera_logs] Records found=%d", len(results))
        return [model_to_dict(r) for r in results], 200
    except Exception as e:
        logger.exception("[READ][camera_logs] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_update_camera_log(record_id: int, data: dict):
    session = get_session()
    try:
        logger.info("[UPDATE][camera_logs] Received | id=%s | data=%s", record_id, data)
        obj = session.query(CameraLogs).filter(CameraLogs.id == record_id).first()
        if not obj:
            logger.warning("[UPDATE][camera_logs] Record not found | id=%s", record_id)
            return {"error": "Record not found"}, 404
        for field in ["camera_id", "store_id", "offline_timestamp",
                      "online_timestamp", "duration", "camera_status"]:
            if field in data:
                logger.info("[UPDATE][camera_logs] Field=%s | old=%s | new=%s", field, getattr(obj, field), data[field])
                setattr(obj, field, data[field])
        session.commit()
        session.refresh(obj)
        logger.info("[UPDATE][camera_logs] Success | id=%s", record_id)
        return model_to_dict(obj), 200
    except Exception as e:
        session.rollback()
        logger.exception("[UPDATE][camera_logs] Exception | %s", e)
        return {"error": str(e)}, 500
    finally:
        session.close()


def db_delete_camera_log(record_id: int, delete_type: str):
    logger.info("[DELETE][camera_logs] Received | id=%s | delete_type=%s", record_id, delete_type)
    return execute_delete(CameraLogs, "id", record_id, delete_type)


@crud_bp.route("/camera_logs/create", methods=["POST"])
def create_camera_log():
    data = request.get_json(silent=True) or {}
    logger.info("[ROUTE][camera_logs] POST /create | payload=%s", data)
    result, status = db_create_camera_log(data)
    return jsonify(result), status


@crud_bp.route("/camera_logs/read", methods=["GET"])
def read_camera_logs():
    params = request.args.to_dict()
    logger.info("[ROUTE][camera_logs] GET /read | query_params=%s", params)
    result, status = db_read_camera_logs(params)
    return jsonify(result), status


@crud_bp.route("/camera_logs/update/<int:record_id>", methods=["PUT"])
def update_camera_log(record_id):
    data = request.get_json(silent=True) or {}
    logger.info("[ROUTE][camera_logs] PUT /update/%s | payload=%s", record_id, data)
    result, status = db_update_camera_log(record_id, data)
    return jsonify(result), status


@crud_bp.route("/camera_logs/delete/<int:record_id>", methods=["DELETE"])
def delete_camera_log(record_id):
    delete_type = request.args.get("delete_type", "")
    logger.info("[ROUTE][camera_logs] DELETE /delete/%s | delete_type=%s", record_id, delete_type)
    result, status = db_delete_camera_log(record_id, delete_type)
    return jsonify(result), status