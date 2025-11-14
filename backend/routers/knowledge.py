from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from typing import List, Optional
import os

from database import get_db
from models import User, Document, DocumentShare
from schemas import (Document as DocumentSchema, DocumentSearchRequest, DocumentSearchResult,
                     DocumentShareCreate, DocumentShareResponse, DocumentVisibilityUpdate, User as UserSchema)
from auth_utils import get_current_user
from sqlalchemy import or_
from services.file_service import FileService
from services.knowledge_service import KnowledgeService
from services.ai_service import AIService

router = APIRouter()

@router.get("/documents", response_model=List[DocumentSchema])
async def get_documents(
    category: Optional[str] = None,
    limit: Optional[int] = 50,
    view: Optional[str] = "all",  # all, my, shared
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get documents in knowledge base with visibility and department-based filtering"""
    try:
        query = db.query(Document).join(User, Document.uploaded_by == User.id)

        # DEPARTMENT-BASED ACCESS CONTROL
        # Only admins can see all departments, regular users see only their department
        if current_user.role != "admin":
            # Filter to only show documents from same department
            # This ensures department isolation
            query = query.filter(User.department == current_user.department)

        # Apply view filter
        if view == "my":
            # Show only documents uploaded by current user
            query = query.filter(Document.uploaded_by == current_user.id)
        elif view == "shared":
            # Show only documents shared with current user (within their department)
            shared_doc_ids = db.query(DocumentShare.document_id).filter(
                DocumentShare.shared_with_user_id == current_user.id
            ).subquery()
            query = query.filter(Document.id.in_(shared_doc_ids))
        else:
            # Show all accessible documents (default)
            # Documents user can see within their department:
            # 1. Public documents (visibility = 'public')
            # 2. Shared documents (visibility = 'shared')
            # 3. Documents uploaded by user
            # 4. Documents explicitly shared with user (visibility = 'private' but shared)
            shared_doc_ids = db.query(DocumentShare.document_id).filter(
                DocumentShare.shared_with_user_id == current_user.id
            ).subquery()

            query = query.filter(
                or_(
                    Document.visibility == 'public',
                    Document.visibility == 'shared',
                    Document.uploaded_by == current_user.id,
                    Document.id.in_(shared_doc_ids)
                )
            )

        if category and category != "all":
            query = query.filter(Document.category == category)

        documents = query.order_by(Document.created_at.desc()).limit(limit).all()
        
        # Enhance documents with uploader information
        result = []
        for doc in documents:
            doc_dict = {
                "id": doc.id,
                "title": doc.title,
                "filename": doc.filename,
                "file_size": doc.file_size,
                "summary": doc.summary,
                "category": doc.category,
                "uploaded_by": doc.uploaded_by,
                "visibility": doc.visibility,
                "created_at": doc.created_at,
                "uploader_name": None,
                "uploader_department": None,
                "uploader_email": None
            }
            
            # Get uploader information
            if doc.uploaded_by:
                uploader = db.query(User).filter(User.id == doc.uploaded_by).first()
                if uploader:
                    doc_dict["uploader_name"] = uploader.name
                    doc_dict["uploader_department"] = uploader.department
                    doc_dict["uploader_email"] = uploader.email
            
            result.append(doc_dict)
        
        return result

    except Exception as e:
        print(f"Error getting documents: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve documents"
        )

@router.post("/documents/{document_id}/visibility")
async def update_document_visibility(
    document_id: int,
    visibility_update: DocumentVisibilityUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Update document visibility (private/shared/public)"""
    try:
        document = db.query(Document).filter(Document.id == document_id).first()

        if not document:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Document not found"
            )

        # Only owner or admin can change visibility
        if current_user.role != "admin" and document.uploaded_by != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not enough permissions"
            )

        # Validate visibility value
        if visibility_update.visibility not in ["private", "shared", "public"]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid visibility value. Must be 'private', 'shared', or 'public'"
            )

        document.visibility = visibility_update.visibility
        db.commit()
        db.refresh(document)

        return {"message": "Visibility updated successfully", "visibility": document.visibility}

    except HTTPException:
        raise
    except Exception as e:
        print(f"Error updating visibility: {e}")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update visibility"
        )

@router.post("/documents/{document_id}/share", response_model=List[DocumentShareResponse])
async def share_document(
    document_id: int,
    share_data: DocumentShareCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Share a document with specific users"""
    try:
        document = db.query(Document).filter(Document.id == document_id).first()

        if not document:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Document not found"
            )

        # Only owner or admin can share
        if current_user.role != "admin" and document.uploaded_by != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not enough permissions"
            )

        shares = []
        for user_id in share_data.user_ids:
            # Check if user exists
            user = db.query(User).filter(User.id == user_id).first()
            if not user:
                continue

            # Check if already shared
            existing_share = db.query(DocumentShare).filter(
                DocumentShare.document_id == document_id,
                DocumentShare.shared_with_user_id == user_id
            ).first()

            if not existing_share:
                share = DocumentShare(
                    document_id=document_id,
                    shared_with_user_id=user_id,
                    permission="view"
                )
                db.add(share)
                shares.append(share)

        db.commit()

        # Refresh and return all shares for this document
        all_shares = db.query(DocumentShare).filter(
            DocumentShare.document_id == document_id
        ).all()

        return all_shares

    except HTTPException:
        raise
    except Exception as e:
        print(f"Error sharing document: {e}")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to share document"
        )

@router.delete("/documents/{document_id}/share/{user_id}")
async def unshare_document(
    document_id: int,
    user_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Remove document sharing for a specific user"""
    try:
        document = db.query(Document).filter(Document.id == document_id).first()

        if not document:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Document not found"
            )

        # Only owner or admin can unshare
        if current_user.role != "admin" and document.uploaded_by != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not enough permissions"
            )

        share = db.query(DocumentShare).filter(
            DocumentShare.document_id == document_id,
            DocumentShare.shared_with_user_id == user_id
        ).first()

        if share:
            db.delete(share)
            db.commit()

        return {"message": "Document unshared successfully"}

    except HTTPException:
        raise
    except Exception as e:
        print(f"Error unsharing document: {e}")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to unshare document"
        )

@router.get("/documents/{document_id}/shares", response_model=List[DocumentShareResponse])
async def get_document_shares(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get list of users a document is shared with"""
    try:
        document = db.query(Document).filter(Document.id == document_id).first()

        if not document:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Document not found"
            )

        # Only owner or admin can view shares
        if current_user.role != "admin" and document.uploaded_by != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not enough permissions"
            )

        shares = db.query(DocumentShare).filter(
            DocumentShare.document_id == document_id
        ).all()

        return shares

    except HTTPException:
        raise
    except Exception as e:
        print(f"Error getting shares: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve shares"
        )

@router.get("/users", response_model=List[UserSchema])
async def get_users_list(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get list of users for sharing"""
    try:
        users = db.query(User).filter(
            User.id != current_user.id,
            User.is_active == True
        ).all()
        return users

    except Exception as e:
        print(f"Error getting users: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve users"
        )

@router.post("/upload")
async def upload_documents(
    files: List[UploadFile] = File(...),
    category: str = Form("other"),
    visibility: str = Form("shared"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Upload multiple documents to knowledge base"""
    try:
        file_service = FileService()
        knowledge_service = KnowledgeService(db)
        ai_service = AIService()
        
        # Validate category
        valid_categories = ["policy", "procedure", "manual", "guide", "other", "auto"]
        if category not in valid_categories:
            category = "other"
        
        results = []
        
        for file in files:
            try:
                # Save file
                file_result = await file_service.save_file(file)
                
                if not file_result["valid"]:
                    results.append({
                        "filename": file.filename,
                        "status": "failed",
                        "message": file_result["error"]
                    })
                    continue
                
                # Extract text content
                content = await file_service.extract_text(
                    file_result["file_path"],
                    file_result["content_type"]
                )
                
                if not content.strip():
                    results.append({
                        "filename": file.filename,
                        "status": "failed",
                        "message": "No text content could be extracted"
                    })
                    continue
                
                # Generate summary and auto-categorize (with fallback)
                try:
                    summary = await ai_service.generate_summary(content)
                except Exception as e:
                    print(f"Summary generation failed: {e}")
                    summary = "Summary not available"

                try:
                    auto_category = await ai_service.categorize_document(
                        file.filename, content
                    )
                except Exception as e:
                    print(f"Categorization failed: {e}")
                    auto_category = "other"

                # Use provided category or auto-detected
                final_category = category if category != "auto" else auto_category
                
                # Validate visibility
                valid_visibility = ["private", "shared", "public"]
                if visibility not in valid_visibility:
                    visibility = "shared"

                # Create document record
                document = Document(
                    title=os.path.splitext(file.filename)[0],
                    filename=file_result["filename"],
                    file_path=file_result["file_path"],
                    file_size=file_result["size"],
                    content=content,
                    summary=summary,
                    category=final_category,
                    uploaded_by=current_user.id,
                    visibility=visibility
                )
                
                db.add(document)
                db.flush()  # Get document ID
                
                # Process for vector database
                chunks = knowledge_service.chunk_text(content)
                if chunks:
                    await knowledge_service.add_document_to_vector_db(document, chunks)
                
                results.append({
                    "filename": file.filename,
                    "status": "success",
                    "document_id": document.id,
                    "message": "Document uploaded successfully"
                })
                
            except Exception as e:
                print(f"Error processing file {file.filename}: {e}")
                results.append({
                    "filename": file.filename,
                    "status": "failed",
                    "message": str(e)
                })
        
        db.commit()
        
        success_count = len([r for r in results if r["status"] == "success"])
        failed_count = len(results) - success_count
        
        return {
            "success_count": success_count,
            "failed_count": failed_count,
            "files": results
        }
        
    except Exception as e:
        import traceback
        print(f"Upload error: {e}")
        print(f"Full traceback: {traceback.format_exc()}")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to upload documents: {str(e)}"
        )

@router.get("/search")
async def search_documents(
    q: str,
    category: Optional[str] = None,
    limit: Optional[int] = 10,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Search documents using vector similarity"""
    try:
        knowledge_service = KnowledgeService(db)
        
        results = await knowledge_service.search_documents(
            query=q,
            limit=limit,
            category_filter=category
        )
        
        # Convert to response format
        documents = []
        for result in results:
            doc = db.query(Document).filter(Document.id == result["id"]).first()
            if doc:
                documents.append({
                    "id": doc.id,
                    "title": doc.title,
                    "filename": doc.filename,
                    "file_size": doc.file_size,
                    "summary": doc.summary,
                    "category": doc.category,
                    "created_at": doc.created_at,
                    "relevance_score": result["relevance_score"],
                    "matched_content": result["content"][:200] + "..." if len(result["content"]) > 200 else result["content"]
                })
        
        return documents
        
    except Exception as e:
        print(f"Search error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Search failed"
        )

@router.get("/documents/{document_id}")
async def get_document(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get specific document details"""
    try:
        document = db.query(Document).filter(Document.id == document_id).first()
        
        if not document:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Document not found"
            )
        
        return {
            "id": document.id,
            "title": document.title,
            "filename": document.filename,
            "file_size": document.file_size,
            "content": document.content,
            "summary": document.summary,
            "category": document.category,
            "uploaded_by": document.uploaded_by,
            "created_at": document.created_at,
            "updated_at": document.updated_at
        }
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"Error getting document: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve document"
        )

@router.delete("/documents/{document_id}")
async def delete_document(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Delete a document"""
    try:
        document = db.query(Document).filter(Document.id == document_id).first()
        
        if not document:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Document not found"
            )
        
        # Check permissions (admin or owner)
        if current_user.role != "admin" and document.uploaded_by != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Not enough permissions"
            )
        
        # Remove from vector database
        knowledge_service = KnowledgeService(db)
        await knowledge_service.delete_document_from_vector_db(document_id)
        
        # Delete file from disk
        file_service = FileService()
        file_service.delete_file(document.file_path)
        
        # Delete from database
        db.delete(document)
        db.commit()
        
        return {"message": "Document deleted successfully"}
        
    except HTTPException:
        raise
    except Exception as e:
        print(f"Error deleting document: {e}")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete document"
        )

@router.get("/stats")
async def get_knowledge_stats(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get knowledge base statistics"""
    try:
        knowledge_service = KnowledgeService(db)
        stats = await knowledge_service.get_document_stats()
        
        return stats
        
    except Exception as e:
        print(f"Error getting knowledge stats: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve statistics"
        )

@router.get("/categories")
async def get_categories(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Get available document categories"""
    try:
        categories = db.query(Document.category).distinct().all()
        category_list = [cat[0] for cat in categories if cat[0]]

        return {
            "categories": category_list,
            "predefined": ["policy", "procedure", "manual", "guide", "other"]
        }

    except Exception as e:
        print(f"Error getting categories: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve categories"
        )

@router.get("/documents/{document_id}/download")
async def download_document(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Download or view a document file"""
    try:
        document = db.query(Document).filter(Document.id == document_id).first()

        if not document:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Document not found"
            )

        # Check if file exists
        if not os.path.exists(document.file_path):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="File not found on server"
            )

        # Determine content type and disposition based on file extension
        filename_lower = document.filename.lower()

        if filename_lower.endswith('.pdf'):
            content_disposition = "inline"
            media_type = "application/pdf"
        elif filename_lower.endswith('.md'):
            content_disposition = "attachment"
            media_type = "text/markdown"
        elif filename_lower.endswith('.txt'):
            content_disposition = "inline"
            media_type = "text/plain"
        elif filename_lower.endswith(('.doc', '.docx')):
            content_disposition = "attachment"
            media_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        else:
            content_disposition = "attachment"
            media_type = "application/octet-stream"

        return FileResponse(
            path=document.file_path,
            filename=document.filename,
            media_type=media_type,
            headers={
                "Content-Disposition": f'{content_disposition}; filename="{document.filename}"'
            }
        )

    except HTTPException:
        raise
    except Exception as e:
        print(f"Error downloading document: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to download document"
        )