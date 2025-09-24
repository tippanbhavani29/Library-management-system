import os
from supabase import create_client, Client
from datetime import datetime, timedelta
from dotenv import load_dotenv

# Load env variables
load_dotenv()
url = os.getenv("SUPABASE_URL")
key = os.getenv("SUPABASE_KEY")
supabase: Client = create_client(url, key)

# -----------------------------
# 1. CREATE
# -----------------------------
def add_member(name: str, email: str):
    return supabase.table("members").insert({"name": name, "email": email}).execute()

def add_book(title: str, author: str, category: str, stock: int):
    return supabase.table("books").insert(
        {"title": title, "author": author, "category": category, "stock": stock}
    ).execute()

# -----------------------------
# 2. READ
# -----------------------------
def list_books():
    return supabase.table("books").select("*").execute()

def search_books(term: str):
    return supabase.table("books").select("*").or_(
        f"title.ilike.%{term}%,author.ilike.%{term}%,category.ilike.%{term}%"
    ).execute()

def get_member(member_id: int):
    member = supabase.table("members").select("*").eq("member_id", member_id).execute()
    borrowed = (
        supabase.table("borrow_records")
        .select("*, books(title,author)")
        .eq("member_id", member_id)
        .is_("return_date", None)
        .execute()
    )
    return member, borrowed

# -----------------------------
# 3. UPDATE
# -----------------------------
def update_book_stock(book_id: int, new_stock: int):
    return supabase.table("books").update({"stock": new_stock}).eq("book_id", book_id).execute()

def update_member(member_id: int, name: str = None, email: str = None):
    update_data = {}
    if name: update_data["name"] = name
    if email: update_data["email"] = email
    return supabase.table("members").update(update_data).eq("member_id", member_id).execute()

# -----------------------------
# 4. DELETE
# -----------------------------
def delete_member(member_id: int):
    borrowed = (
        supabase.table("borrow_records")
        .select("*")
        .eq("member_id", member_id)
        .is_("return_date", None)
        .execute()
    )
    if borrowed.data:
        return {"error": "Member has active borrowed books"}
    return supabase.table("members").delete().eq("member_id", member_id).execute()

def delete_book(book_id: int):
    borrowed = (
        supabase.table("borrow_records")
        .select("*")
        .eq("book_id", book_id)
        .is_("return_date", None)
        .execute()
    )
    if borrowed.data:
        return {"error": "Book is currently borrowed"}
    return supabase.table("books").delete().eq("book_id", book_id).execute()

# -----------------------------
# 5. BORROW BOOK (Transaction)
# -----------------------------
def borrow_book(member_id: int, book_id: int):
    book = supabase.table("books").select("stock").eq("book_id", book_id).single().execute()
    if not book.data or book.data["stock"] <= 0:
        return {"error": "Book not available"}

    # decrease stock
    supabase.table("books").update({"stock": book.data["stock"] - 1}).eq("book_id", book_id).execute()
    # insert borrow record
    return supabase.table("borrow_records").insert(
        {"member_id": member_id, "book_id": book_id}
    ).execute()

# -----------------------------
# 6. RETURN BOOK (Transaction)
# -----------------------------
def return_book(record_id: int):
    record = supabase.table("borrow_records").select("*").eq("record_id", record_id).single().execute()
    if not record.data or record.data["return_date"]:
        return {"error": "Invalid or already returned record"}

    book_id = record.data["book_id"]
    # update borrow record with return_date
    supabase.table("borrow_records").update({"return_date": datetime.utcnow().isoformat()}).eq("record_id", record_id).execute()
    # increase stock
    book = supabase.table("books").select("stock").eq("book_id", book_id).single().execute()
    return supabase.table("books").update({"stock": book.data["stock"] + 1}).eq("book_id", book_id).execute()

# -----------------------------
# 7. REPORTS
# -----------------------------
def top_n_most_borrowed(n=5):
    return supabase.rpc("top_borrowed_books", {"limit_n": n}).execute()

def overdue_members(days=14):
    cutoff = (datetime.utcnow() - timedelta(days=days)).isoformat()
    return supabase.table("borrow_records").select(
        "*, members(name,email), books(title)"
    ).is_("return_date", None).lt("borrow_date", cutoff).execute()

def total_borrowed_per_member():
    return supabase.rpc("borrow_count_per_member").execute()

# -----------------------------
# DEMO USAGE
# -----------------------------
if __name__ == "__main__":
    # 1. Create
    print(add_member("Alice", "alice@example.com"))
    print(add_book("Atomic Habits", "James Clear", "Self-help", 3))

    # 2. Read
    print(list_books().data)
    print(search_books("Habits").data)

    # 3. Update
    print(update_book_stock(1, 10))

    # 5. Borrow book
    print(borrow_book(1, 1))  # Alice borrows book 1

    # 6. Return book
    print(return_book(1))  # record_id = 1
