import hashlib, re, secrets, shutil, uuid
from pathlib import Path
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import JSONResponse, FileResponse
from sqlalchemy import func, or_
from sqlalchemy.orm import Session
from .config import settings
from .database import get_db
from .models import App, AppVersion, AuditLog, Download, Review, User, Wishlist
from .schemas import AppCreate, AppUpdate, LoginIn, ProfileUpdate, RegisterIn, ReviewIn, VerifyIn
from .security import admin_user, create_access_token, current_user, hash_password, make_random_token, token_hash, verified_user, verify_password
from .services import clamav_scan, send_verification_email

router = APIRouter()

def user_out(u):
    return {"id":u.id,"email":u.email,"display_name":u.display_name,"username":u.username,"avatar_url":u.avatar_url,"bio":u.bio,"role":u.role,"is_verified":u.is_verified}

def session_response(user):
    response = JSONResponse({"user":user_out(user)})
    response.set_cookie("ab_access",create_access_token(user.id),httponly=True,secure=settings.cookie_secure,samesite=settings.cookie_samesite,max_age=settings.access_token_minutes*60,path="/")
    return response

def app_out(a, db):
    latest = sorted([v for v in a.versions if v.published],key=lambda x:x.created_at,reverse=True)
    avg = db.query(func.avg(Review.rating)).filter(Review.app_id==a.id,Review.visible.is_(True)).scalar()
    return {"id":a.id,"slug":a.slug,"name":a.name,"short_description":a.short_description,"description":a.description,"category":a.category,"platform":a.platform,"publisher":a.publisher,"featured":a.featured,"downloads_count":a.downloads_count,"rating":round(float(avg),1) if avg else None,"latest_version":latest[0].version if latest else None,"file_size":latest[0].file_size if latest else None}

@router.post("/auth/register")
def register(data:RegisterIn,db:Session=Depends(get_db)):
    email=data.email.lower()
    if db.query(User).filter(func.lower(User.email)==email).first(): raise HTTPException(409,"Email already registered.")
    token=make_random_token()
    user=User(email=email,password_hash=hash_password(data.password),display_name=data.display_name.strip(),verification_token_hash=token_hash(token))
    db.add(user); db.commit()
    try: send_verification_email(email,token)
    except Exception:
        db.delete(user); db.commit(); raise HTTPException(503,"Email service is unavailable.")
    return {"message":"Account created. Verify your email before signing in."}

@router.post("/auth/verify")
def verify_email(data:VerifyIn,db:Session=Depends(get_db)):
    user=db.query(User).filter_by(verification_token_hash=token_hash(data.token)).first()
    if not user: raise HTTPException(400,"Invalid or expired verification token.")
    user.is_verified=True; user.verification_token_hash=None
    if user.email.lower()==settings.owner_email.lower(): user.role="owner_admin"
    db.commit(); return {"message":"Email verified."}

@router.post("/auth/login")
def login(data:LoginIn,db:Session=Depends(get_db)):
    user=db.query(User).filter(func.lower(User.email)==data.email.lower()).first()
    if not user or not user.password_hash or not verify_password(data.password,user.password_hash): raise HTTPException(401,"Email or password is incorrect.")
    if not user.is_active: raise HTTPException(403,"Account disabled.")
    if not user.is_verified: raise HTTPException(403,"Verify your email first.")
    if user.email.lower()==settings.owner_email.lower(): user.role="owner_admin"; db.commit()
    return session_response(user)

@router.post("/auth/logout")
def logout():
    r=JSONResponse({"message":"Signed out."}); r.delete_cookie("ab_access",path="/"); return r

@router.get("/auth/me")
def me(user:User=Depends(current_user)): return {"user":user_out(user)}

@router.get("/apps")
def list_apps(q:str="",category:str="",platform:str="",sort:str="new",db:Session=Depends(get_db)):
    query=db.query(App).filter(App.published.is_(True))
    if q:
        term=f"%{q[:80]}%"; query=query.filter(or_(App.name.ilike(term),App.short_description.ilike(term),App.description.ilike(term)))
    if category: query=query.filter(App.category==category)
    if platform: query=query.filter(App.platform==platform)
    query=query.order_by(App.downloads_count.desc() if sort=="popular" else App.name.asc() if sort=="name" else App.created_at.desc())
    return [app_out(a,db) for a in query.limit(100).all()]

@router.get("/apps/{slug}")
def app_detail(slug:str,db:Session=Depends(get_db)):
    a=db.query(App).filter_by(slug=slug,published=True).first()
    if not a: raise HTTPException(404,"App not found.")
    out=app_out(a,db)
    out["versions"]=[{"id":v.id,"version":v.version,"platform":v.platform,"file_size":v.file_size,"sha256":v.sha256,"release_notes":v.release_notes} for v in a.versions if v.published]
    out["reviews"]=[{"rating":r.rating,"body":r.body,"user":r.user.display_name} for r in a.reviews if r.visible]
    return out

@router.get("/apps/{app_id}/download")
def download_app(app_id:int,db:Session=Depends(get_db),user:User|None=Depends(current_user)):
    a=db.query(App).filter_by(id=app_id,published=True).first()
    if not a: raise HTTPException(404,"App not found.")
    v=db.query(AppVersion).filter_by(app_id=a.id,published=True).order_by(AppVersion.created_at.desc()).first()
    if not v: raise HTTPException(404,"No published release.")
    path=settings.storage_path/"releases"/v.stored_name
    if not path.is_file(): raise HTTPException(410,"Release file unavailable.")
    a.downloads_count+=1; db.add(Download(user_id=user.id if user else None,app_id=a.id,version_id=v.id)); db.commit()
    return FileResponse(path,filename=v.filename,media_type="application/octet-stream")

@router.get("/me/profile")
def profile(user:User=Depends(verified_user)): return user_out(user)

@router.patch("/me/profile")
def update_profile(data:ProfileUpdate,db:Session=Depends(get_db),user:User=Depends(verified_user)):
    user.display_name=data.display_name; user.username=data.username; user.bio=data.bio; db.commit(); return user_out(user)

@router.get("/me/wishlist")
def wishlist(db:Session=Depends(get_db),user:User=Depends(verified_user)):
    ids=[w.app_id for w in db.query(Wishlist).filter_by(user_id=user.id).all()]
    return [app_out(a,db) for a in db.query(App).filter(App.id.in_(ids)).all()]

@router.post("/me/wishlist/{app_id}")
def toggle_wishlist(app_id:int,db:Session=Depends(get_db),user:User=Depends(verified_user)):
    row=db.query(Wishlist).filter_by(user_id=user.id,app_id=app_id).first()
    if row: db.delete(row); message="Removed from wishlist."
    else:
        if not db.get(App,app_id): raise HTTPException(404,"App not found.")
        db.add(Wishlist(user_id=user.id,app_id=app_id)); message="Added to wishlist."
    db.commit(); return {"message":message}

@router.post("/apps/{app_id}/reviews")
def save_review(app_id:int,data:ReviewIn,db:Session=Depends(get_db),user:User=Depends(verified_user)):
    if not db.get(App,app_id): raise HTTPException(404,"App not found.")
    r=db.query(Review).filter_by(user_id=user.id,app_id=app_id).first()
    if r: r.rating=data.rating; r.body=data.body
    else: db.add(Review(user_id=user.id,app_id=app_id,rating=data.rating,body=data.body))
    db.commit(); return {"message":"Review saved."}

@router.get("/admin/overview")
def admin_overview(db:Session=Depends(get_db),_:User=Depends(admin_user)):
    return {"users":db.query(User).count(),"apps":db.query(App).count(),"published_apps":db.query(App).filter_by(published=True).count(),"downloads":db.query(Download).count(),"pending_versions":db.query(AppVersion).filter_by(published=False).count()}

@router.get("/admin/apps")
def admin_apps(db:Session=Depends(get_db),_:User=Depends(admin_user)):
    return [{"id":a.id,"name":a.name,"slug":a.slug,"published":a.published,"versions":len(a.versions)} for a in db.query(App).all()]

@router.post("/admin/apps")
def create_app(data:AppCreate,db:Session=Depends(get_db),user:User=Depends(admin_user)):
    base=re.sub(r"[^a-z0-9]+","-",data.name.lower()).strip("-")[:150] or "app"; slug=base
    if db.query(App).filter_by(slug=slug).first(): slug=f"{base}-{secrets.token_hex(3)}"
    a=App(slug=slug,**data.model_dump()); db.add(a); db.flush(); db.add(AuditLog(actor_id=user.id,action="app_created",target=slug)); db.commit(); return {"app":app_out(a,db)}

@router.patch("/admin/apps/{app_id}")
def update_app(app_id:int,data:AppUpdate,db:Session=Depends(get_db),user:User=Depends(admin_user)):
    a=db.get(App,app_id)
    if not a: raise HTTPException(404,"App not found.")
    for k,v in data.model_dump(exclude_unset=True).items(): setattr(a,k,v)
    db.add(AuditLog(actor_id=user.id,action="app_updated",target=a.slug)); db.commit(); return {"message":"App updated."}

@router.delete("/admin/apps/{app_id}")
def delete_app(app_id:int,db:Session=Depends(get_db),user:User=Depends(admin_user)):
    a=db.get(App,app_id)
    if not a: raise HTTPException(404,"App not found.")
    for v in list(a.versions):
        for folder in ("quarantine","releases"):
            p=settings.storage_path/folder/v.stored_name
            if p.exists(): p.unlink()
    slug=a.slug; db.delete(a); db.add(AuditLog(actor_id=user.id,action="app_deleted",target=slug)); db.commit(); return {"message":"App deleted."}

@router.post("/admin/apps/{app_id}/upload")
async def upload_release(app_id:int,version:str=Form(...),platform:str=Form("Android"),release_notes:str=Form(""),file:UploadFile=File(...),db:Session=Depends(get_db),user:User=Depends(admin_user)):
    a=db.get(App,app_id)
    if not a: raise HTTPException(404,"App not found.")
    filename=Path(file.filename or "package").name; suffix=Path(filename).suffix.lower()
    allowed={".apk":"Android",".exe":"Windows",".msi":"Windows"}
    if suffix not in allowed or platform not in {"Android","Windows"}: raise HTTPException(415,"Only APK, EXE and MSI packages are supported.")
    q=settings.storage_path/"quarantine"; q.mkdir(parents=True,exist_ok=True); (settings.storage_path/"releases").mkdir(parents=True,exist_ok=True)
    stored=uuid.uuid4().hex; path=q/stored; digest=hashlib.sha256(); size=0
    try:
        with path.open("wb") as out:
            while chunk:=await file.read(1024*1024):
                size+=len(chunk)
                if size>settings.max_upload_mb*1024*1024: raise HTTPException(413,"Upload too large.")
                digest.update(chunk); out.write(chunk)
        with path.open("rb") as f: header=f.read(8)
        valid=(suffix==".apk" and header[:2]==b"PK") or (suffix==".exe" and header[:2]==b"MZ") or (suffix==".msi" and header[:4]==bytes.fromhex("d0cf11e0"))
        if size<8 or not valid: raise HTTPException(415,"File signature does not match the file type.")
        scan=clamav_scan(path)
        if scan in {"infected","scan_error"}: raise HTTPException(400 if scan=="infected" else 503,"Security scan did not pass.")
        v=AppVersion(app_id=a.id,version=version[:40],filename=filename[:255],stored_name=stored,platform=platform,file_size=size,sha256=digest.hexdigest(),scan_status=scan,release_notes=release_notes[:5000])
        db.add(v); db.add(AuditLog(actor_id=user.id,action="release_uploaded",target=f"{a.slug}:{version}")); db.commit()
        return {"message":"Uploaded to quarantine for review.","version_id":v.id,"scan_status":scan,"sha256":v.sha256}
    except Exception:
        if path.exists(): path.unlink()
        raise
    finally: await file.close()

@router.post("/admin/versions/{version_id}/approve")
def approve_release(version_id:int,db:Session=Depends(get_db),user:User=Depends(admin_user)):
    v=db.get(AppVersion,version_id)
    if not v: raise HTTPException(404,"Version not found.")
    if v.scan_status=="infected": raise HTTPException(400,"Flagged file cannot be approved.")
    src=settings.storage_path/"quarantine"/v.stored_name; dst=settings.storage_path/"releases"/v.stored_name
    if src.exists(): shutil.move(str(src),str(dst))
    elif not dst.exists(): raise HTTPException(410,"Uploaded file missing.")
    v.manually_approved=True; db.add(AuditLog(actor_id=user.id,action="release_approved",target=str(v.id))); db.commit(); return {"message":"Approved for publishing."}

@router.post("/admin/versions/{version_id}/publish")
def publish_release(version_id:int,db:Session=Depends(get_db),user:User=Depends(admin_user)):
    v=db.get(AppVersion,version_id)
    if not v: raise HTTPException(404,"Version not found.")
    if not v.manually_approved and v.scan_status!="clean": raise HTTPException(400,"Approve security review first.")
    if not (settings.storage_path/"releases"/v.stored_name).is_file(): raise HTTPException(410,"Release file missing.")
    v.published=True; v.app.published=True; db.add(AuditLog(actor_id=user.id,action="release_published",target=str(v.id))); db.commit(); return {"message":"Release published."}
