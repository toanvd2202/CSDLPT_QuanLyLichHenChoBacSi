import streamlit as st
import pandas as pd
import calendar
from datetime import datetime
import pyodbc

# ————— Page config —————
st.set_page_config(page_title="Dashboard bác sĩ", layout="wide")

# ————— Custom CSS —————
st.markdown("""
<style>
    .table-card, .calendar-card {
        background: white;
        border-radius: 8px;
        padding: 16px;
        margin-bottom: 16px;
    }
    div.stButton > button {
        border-radius: 8px;
        padding: 6px 12px;
        font-weight: bold;
    }
    .btn-view button {
        background-color: #4caf50 !important;
        color: white !important;
    }
    .btn-del button {
        background-color: #f44336 !important;
        color: white !important;
    }
    .stApp, .main { background-color: #a8ddf0; }
    .today{
        background-color: #ffef96 !important;
        font-weight: bold;
        border-radius: 50%;
        display: inline-block;
        width: 1.5em; height: 1.5em; text-align: center;
    }
    .stTable > div { background-color: #FFFFFF !important; border-radius: 8px; }
</style>
""", unsafe_allow_html=True)

# Hàm kết nối DB chính
def connect_to_db():
    return pyodbc.connect(
        "DRIVER={ODBC Driver 17 for SQL Server};"
        "SERVER=localhost,14330;"
        "DATABASE=DKLH;"
        "UID=saa;"
        "PWD=12"
    )

# ————— Hàm lấy thông tin bác sĩ —————
@st.cache_data(ttl=300)
def fetch_doctor_info(email):
    conn = connect_to_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM BACSI WHERE Email = ?", (email,))
    row = cur.fetchone()
    cols = [col[0] for col in cur.description] if cur.description else []
    conn.close()
    if row:
        return dict(zip(cols, row))
    return None

# Lấy chi tiết BN
@st.cache_data(ttl=60)
def fetch_patient(bn_id):
    conn = connect_to_db(); cur=conn.cursor()
    cur.execute("""
      SELECT HoTen, Tuoi, DiaChi, TenBenh, SoCCCD, SoThe
      FROM BENHNHAN WHERE [BN.ID]=?
    """, (bn_id,))
    row = cur.fetchone(); conn.close()
    return row

@st.cache_data(ttl=60)
def fetch_appointments(bs_id):
    conn = connect_to_db()
    cur = conn.cursor()
    cur.execute("""
       SELECT 
            L.[LH.ID], 
            L.[BN.ID], 
            L.[ThoiGianHen], 
            L.[TrangThai],
            D.[PK.ID] AS PK
        FROM [LICHHEN] AS L
        INNER JOIN [BACSI]  AS D
            ON L.[BS.ID] = D.[BS.ID]
        WHERE L.[BS.ID] = ?
        ORDER BY L.[ThoiGianHen]
    """, (bs_id,))
    cols = ["Ma LH", "Ma BN", "Thoi gian hen", "Trang thai", "PK"]
    rows = cur.fetchall()
    data = []
    for row in rows:
        # ensure row length matches cols; if not, skip malformed rows
        if len(row) >= len(cols):
            data.append(dict(zip(cols, row[:len(cols)])))
        else:
            # create dict filling None for missing
            vals = list(row) + [None] * (len(cols) - len(row))
            data.append(dict(zip(cols, vals)))
    conn.close()
    return pd.DataFrame(data, columns=cols)

# ---------- New: role check functions and UI adjustments ----------

def get_site_conn_str(pk_id):
    """Trả về connection string cho site con theo PK.ID (cập nhật host/instance nếu cần)."""
    site_conns = {
        1: "DRIVER={ODBC Driver 17 for SQL Server};SERVER=LAPTOP-21LUI0VE\MSQLSERVER1;DATABASE=DKLH;UID=saa;PWD=12",
        2: "DRIVER={ODBC Driver 17 for SQL Server};SERVER=LAPTOP-21LUI0VE\MSQLSERVER2;DATABASE=DKLH;UID=saa;PWD=12",
        3: "DRIVER={ODBC Driver 17 for SQL Server};SERVER=LAPTOP-21LUI0VE\MSQLSERVER3;DATABASE=DKLH;UID=saa;PWD=12",
    }
    return site_conns.get(pk_id)


def get_db_roles_for_principal(principal_name, conn=None):
    """Trả về set các role mà principal_name là member (tên principal trong database).
    Nếu truyền đối tượng connection `conn`, hàm sẽ sử dụng connection đó (dùng để kiểm tra trên site con).
    """
    roles = set()
    if not principal_name:
        return roles
    try:
        close_conn = False
        if conn is None:
            conn = connect_to_db()
            close_conn = True
        cur = conn.cursor()
        cur.execute("""
            SELECT roleprin.name
            FROM sys.database_role_members drm
            JOIN sys.database_principals roleprin
              ON drm.role_principal_id = roleprin.principal_id
            JOIN sys.database_principals memberprin
              ON drm.member_principal_id = memberprin.principal_id
            WHERE memberprin.name = ?
        """, (str(principal_name),))
        for r in cur.fetchall():
            roles.add(r[0])
        if close_conn:
            conn.close()
    except Exception as e:
        # Không dừng chương trình — chỉ thông báo nhẹ ở sidebar
        try:
            st.sidebar.error(f"Lỗi khi kiểm tra role DB cho '{principal_name}': {e}")
        except Exception:
            pass
    return roles


def get_db_roles_for_principal_on_site(principal_name, pk_id):
    """Thử kết nối tới site con (theo PK.ID) và trả về roles của principal ở site đó.
    Nếu không kết nối được sẽ trả về tập rỗng.
    """
    roles = set()
    conn_str = get_site_conn_str(pk_id)
    if not conn_str:
        return roles
    try:
        conn_remote = pyodbc.connect(conn_str, timeout=5)
        roles = get_db_roles_for_principal(principal_name, conn=conn_remote)
        conn_remote.close()
    except Exception as e:
        # hiển thị thông tin nhẹ ở sidebar (không là lỗi fatal)
        try:
            st.sidebar.info(f"Không thể kết nối tới site con PK={pk_id} để kiểm tra role: {e}")
        except Exception:
            pass
    return roles
    try:
        conn = connect_to_db()
        cur = conn.cursor()
        cur.execute("""
            SELECT roleprin.name
            FROM sys.database_role_members drm
            JOIN sys.database_principals roleprin
              ON drm.role_principal_id = roleprin.principal_id
            JOIN sys.database_principals memberprin
              ON drm.member_principal_id = memberprin.principal_id
            WHERE memberprin.name = ?
        """, (str(principal_name),))
        for r in cur.fetchall():
            roles.add(r[0])
        conn.close()
    except Exception as e:
        st.sidebar.error(f"Lỗi khi kiểm tra role DB cho '{principal_name}': {e}")
    return roles

# ————— Bắt buộc phải login —————
if not st.session_state.get("logged_in", False):
    st.warning("⚠️ Bạn chưa đăng nhập.")
    st.stop()

# ————— Sidebar: Thông tin & Role-based Menu —————
st.sidebar.markdown("## 👤 Thông tin tài khoản")
user_email = st.session_state.get("user_email", None)
st.sidebar.markdown(f"**Email:** {user_email or '---'}")

info = fetch_doctor_info(user_email) if user_email else None
bs_id = info.get("BS.ID") if info else None
pk_id = info.get("PK.ID") if info else None
chucvu = info.get("ChucVu") if info else None

# build principal candidates (BS.ID then email)
principal_candidates = []
if bs_id is not None:
    principal_candidates.append(str(bs_id))
if user_email:
    principal_candidates.append(user_email)

# First try to get roles from the site con that contains the PK.ID (preferred)
found_roles = set()
if pk_id is not None:
    for p in principal_candidates:
        found_roles |= get_db_roles_for_principal_on_site(p, pk_id)

# If not found anything on site con, fallback to central DB
if not found_roles:
    for p in principal_candidates:
        found_roles |= get_db_roles_for_principal(p)

# determine app role (site-con roles take precedence)
app_role = "UNKNOWN"
if "BACSI" in found_roles:
    app_role = "BACSI"
elif "PHONGKHAM" in found_roles:
    app_role = "PHONGKHAM"
elif "BENHVIEN" in found_roles:
    app_role = "BENHVIEN"
else:
    if chucvu:
        cv = str(chucvu).upper()
        if "BACSI" in cv:
            app_role = "BACSI"
        elif "PHONGKHAM" in cv:
            app_role = "PHONGKHAM"
        elif "BENHVIEN" in cv:
            app_role = "BENHVIEN"
    if app_role == "UNKNOWN" and info is None:
        # default policy: treat unknown non-logged-in BS as BENHVIEN (adjust if needed)
        app_role = "BENHVIEN"

st.sidebar.markdown(f"**Ứng dụng role:** `{app_role}`")
if bs_id:
    st.sidebar.markdown(f"**BS.ID:** {bs_id}")
if pk_id:
    st.sidebar.markdown(f"**PK.ID:** {pk_id}")
if found_roles:
    st.sidebar.markdown(f"**Roles (DB):** {', '.join(found_roles)}")

# menu composition based on role
menu_items = ["Thông tin cá nhân", "Lịch làm việc"]
# Quyết định mục menu duy nhất (không lặp)
if app_role in ("BENHVIEN", "PHONGKHAM"):
    menu_items.append("Xem danh sách bác sĩ")
elif app_role == "BACSI":
    # BACSI: ẩn Xem bác sĩ và ẩn đổi mật khẩu
    pass
else:
    # Người dùng khác: cho phép đổi mật khẩu
    menu_items.append("Đổi mật khẩu")

# Luôn có nút Đăng xuất
menu_items.append("Đăng xuất")

menu = st.sidebar.selectbox("Chức năng", menu_items)

# if menu == "Đăng xuất":
#     st.session_state.logged_in = False
#     st.experimental_rerun()

if menu == "Đăng xuất":
    #Bat che do hoi
    if not st.session_state.get("confirm_logout"):
        st.session_state.confirm_logout = True

    #Neu dan hoi xac nhan thi hien thi thong bao
    if st.session_state.confirm_logout:
        st.warning("⚠️ Bạn có chắc chắn muốn đăng xuất hay không?")
        col1, col2 = st.columns(2)

        with col1:
            if st.button("✅ Có"):
                #Xoa trang thai hien tai va chuyen ve login.py
                st.session_state.logged_in = False
                st.session_state.confirm_logout = False
                st.query_params
                st.switch_page("login.py")
        with col2:
            if st.button("❌ Không"):
                st.session_state.confirm_logout = False
    st.stop()

# --- handlers for menu items ---
if menu == "Thông tin cá nhân":
    info = fetch_doctor_info(user_email)
    if not info:
        st.error("Không tìm thấy thông tin bác sĩ.")
    else:
        st.title("ℹ️ Thông tin cá nhân")
        keys = ["BS.ID", "PK.ID", "K.ID", "HoTen", "Email", "SDT", "ChucVu", "Tuoi", "Khoa"]
        data = {k: info.get(k, "") for k in keys}
        df = pd.DataFrame.from_dict(data, orient="index", columns=["Giá trị"])
        st.table(df)

elif menu == "Lịch làm việc":
    st.title("📅 Lịch làm việc trong tháng")
    # choose which BS.ID to use
    if app_role == "BACSI" and bs_id:
        the_bs_id = bs_id
    else:
        the_bs_id = st.number_input("Nhập BS.ID để xem lịch", min_value=1, step=1)

    # calendar render (kept minimal)
    now = datetime.now()
    cal = calendar.monthcalendar(now.year, now.month)
    def fmt_day(d):
        if d == 0:
            return ""
        if d == now.day:
            return f"<span class='today'>{d}</span>"
        return str(d)
    df_html = pd.DataFrame([[fmt_day(d) for d in week] for week in cal], columns=["Mon","Tue","Wed","Thu","Fri","Sat","Sun"])
    st.markdown("### Tháng %d / %d" % (now.month, now.year))
    st.markdown(df_html.to_html(escape=False, index=False, classes='calendar-card'), unsafe_allow_html=True)

    # Thêm / Hiển thị cuộc hẹn
    # Nut Thêm
    if st.button("Thêm cuộc hẹn mới", key="btn_them"):
        with st.form("form_them", clear_on_submit=True):
            new_lh = st.number_input("LH.ID", min_value=1, step=1)
            new_bn = st.number_input("BN.ID", min_value=1, step=1)
            ho_ten = st.text_input("Họ tên bệnh nhân")
            tuoi = st.number_input("Tuổi", min_value=0, step=1)
            dia_chi = st.text_input("Địa chỉ")
            ten_benh = st.text_input("Tên bệnh")
            so_cccd = st.text_input("Số CCCD")
            so_the = st.text_input("Số thẻ")
            submit = st.form_submit_button("Lưu")

        if submit:
            # determine pk and bs
            pk_for_save = pk_id if pk_id is not None else 0
            bs_for_save = the_bs_id
            # site connections mapping - update hostnames if needed
            site_conns = {
                1: "DRIVER={ODBC Driver 17 for SQL Server};SERVER=LAPTOP-21LUI0VE\MSQLSERVER1;DATABASE=DKLH;UID=saa;PWD=12",
                2: "DRIVER={ODBC Driver 17 for SQL Server};SERVER=LAPTOP-21LUI0VE\MSQLSERVER2;DATABASE=DKLH;UID=saa;PWD=12",
                3: "DRIVER={ODBC Driver 17 for SQL Server};SERVER=LAPTOP-21LUI0VE\MSQLSERVER3;DATABASE=DKLH;UID=saa;PWD=12",
            }
            conn_str = site_conns.get(pk_for_save)
            success_remote = False
            success_master = False
            try:
                # 1) Lưu ở site con (nếu xác định được)
                if conn_str:
                    conn_c = pyodbc.connect(conn_str)
                    cur_c = conn_c.cursor()
                    cur_c.execute(
                        "INSERT INTO BENHNHAN ([BN.ID], HoTen, Tuoi, DiaChi, TenBenh, SoCCCD, SoThe, rowguid) VALUES (?, ?, ?, ?, ?, ?, ?, NEWSEQUENTIALID())",
                        (new_bn, ho_ten, tuoi, dia_chi, ten_benh, so_cccd, so_the)
                    )
                    cur_c.execute(
                        "INSERT INTO LICHHEN ([LH.ID], [BN.ID], [BS.ID], ThoiGianHen, TrangThai, rowguid) VALUES (?, ?, ?, GETDATE(), 'Da len lich', NEWSEQUENTIALID())",
                        (new_lh, new_bn, bs_for_save)
                    )
                    conn_c.commit()
                    conn_c.close()
                    success_remote = True

                # 2) Lưu ở site chủ
                conn = connect_to_db()
                cur = conn.cursor()
                cur.execute(
                    "INSERT INTO BENHNHAN ([BN.ID], HoTen, Tuoi, DiaChi, TenBenh, SoCCCD, SoThe, rowguid) VALUES (?, ?, ?, ?, ?, ?, ?, NEWSEQUENTIALID())",
                    (new_bn, ho_ten, tuoi, dia_chi, ten_benh, so_cccd, so_the)
                )
                cur.execute(
                    "INSERT INTO LICHHEN ([LH.ID], [BN.ID], [BS.ID], ThoiGianHen, TrangThai, rowguid) VALUES (?, ?, ?, GETDATE(), 'Da len lich', NEWSEQUENTIALID())",
                    (new_lh, new_bn, bs_for_save)
                )
                conn.commit()
                conn.close()
                success_master = True

                # Hiển thị kết quả
                df_new = pd.DataFrame([{
                    'LH.ID': new_lh,
                    'BN.ID': new_bn,
                    'ThoiGianHen': datetime.now(),
                    'TrangThai': 'Da len lich',
                    'PK.ID': pk_for_save
                }])
                st.markdown("#### 📋 Cuộc hẹn vừa tạo")
                st.dataframe(df_new)

                if success_remote and success_master:
                    st.success("✅ Đã lưu thành công (site con + site chủ)")
                elif success_master:
                    st.warning("⚠️ Chỉ lưu được trên site chủ (site con không xác định hoặc lỗi)")
                else:
                    st.error("❌ Lưu thất bại")

                # cập nhật danh sách
                st.session_state.df_appt = fetch_appointments(bs_for_save)
                st.session_state.show_appt = True

            except Exception as e:
                st.error(f"Lỗi khi thêm dữ liệu: {e}")

    # Hiển thị danh sách cuộc hẹn
    if "show_appt" not in st.session_state:
        st.session_state.show_appt = False

    if st.button("Hiển thị danh sách cuộc hẹn"):
        st.session_state.df_appt = fetch_appointments(the_bs_id)
        st.session_state.show_appt = True

    if st.session_state.show_appt:
        df_appt = st.session_state.df_appt
        if df_appt.empty:
            st.info("Chưa có cuộc hẹn nào.")
        else:
            df_appt["Thoi gian hen"] = pd.to_datetime(df_appt["Thoi gian hen"])
            st.dataframe(df_appt, use_container_width=True)

            selected = st.selectbox("🔍 Chọn Mã LH để xem chi tiết bệnh nhân", df_appt["Ma LH"], format_func=lambda x: f"LH.ID = {x}")
            c1, c2, c3 = st.columns(3)
            with c1:
                if st.button("Chi tiết", key="btn_chitiet"):
                    bn_id = int(df_appt.loc[df_appt["Ma LH"] == selected, "Ma BN"].iloc[0])
                    pat = fetch_patient(bn_id)
                    if pat:
                        with st.expander(f"👤 Thông tin BN.ID = {bn_id}", expanded=True):
                            st.write(f"- **Họ tên**   : {pat[0]}")
                            st.write(f"- **Tuổi**     : {pat[1]}")
                            st.write(f"- **Địa chỉ**  : {pat[2]}")
                            st.write(f"- **Tên bệnh** : {pat[3]}")
                            st.write(f"- **CCCD**     : {pat[4]}")
                            st.write(f"- **Số thẻ**   : {pat[5]}")
                    else:
                        st.error("Không tìm thấy bệnh nhân.")

            with c2:
                if st.button("Xóa", key="btn_xoa"):
                    pk_for_selected = int(df_appt.loc[df_appt["Ma LH"] == selected, "PK"].iloc[0])
                    site_map = {1: "LINK10", 2: "LINK20", 3: "LINK30"}
                    linked_srv = site_map.get(pk_for_selected)
                    # Try direct remote connection first
                    site_conns = {
                        1: "DRIVER={ODBC Driver 17 for SQL Server};SERVER=LAPTOP-21LUI0VE\MSQLSERVER1;DATABASE=DKLH;UID=saa;PWD=12",
                        2: "DRIVER={ODBC Driver 17 for SQL Server};SERVER=LAPTOP-21LUI0VE\MSQLSERVER2;DATABASE=DKLH;UID=saa;PWD=12",
                        3: "DRIVER={ODBC Driver 17 for SQL Server};SERVER=LAPTOP-21LUI0VE\MSQLSERVER3;DATABASE=DKLH;UID=saa;PWD=12",
                    }
                    conn_str = site_conns.get(pk_for_selected)
                    try:
                        if conn_str:
                            conn_remote = pyodbc.connect(conn_str, timeout=5)
                            cur_remote = conn_remote.cursor()
                            cur_remote.execute("DELETE FROM LICHHEN WHERE [LH.ID] = ?", (selected,))
                            conn_remote.commit()
                            conn_remote.close()
                            st.success(f"Đã xóa LH.ID={selected} ở site con PK={pk_for_selected}")
                        else:
                            st.warning("Không xác định được connection cho site con; sẽ thử xóa qua linked server nếu có.")
                            if linked_srv:
                                conn = connect_to_db(); cur = conn.cursor()
                                cur.execute(f"EXEC('DELETE FROM DKLH.dbo.LICHHEN WHERE [LH.ID] = {selected}') AT {linked_srv}")
                                # consume result sets
                                while cur.nextset():
                                    pass
                                conn.commit(); conn.close()
                                st.success(f"Đã xóa LH.ID={selected} qua linked server {linked_srv}")
                    except Exception as e:
                        st.error(f"Lỗi khi xóa ở site con: {e}")

                    # xóa ở site chủ
                    try:
                        conn = connect_to_db(); cur = conn.cursor()
                        cur.execute("DELETE FROM LICHHEN WHERE [LH.ID] = ?", (selected,))
                        conn.commit(); conn.close()
                        st.success(f"Đã xóa LH.ID={selected} ở site chủ")
                        st.session_state.df_appt = df_appt[df_appt["Ma LH"] != selected].reset_index(drop=True)
                        if st.session_state.df_appt.empty:
                            st.session_state.show_appt = False
                    except Exception as e:
                        st.error(f"Lỗi khi xóa ở site chủ: {e}")

            with c3:
                if st.button("Sửa thông tin", key="btn_sua"):
                    st.info("Chức năng sửa - mở form cập nhật (bạn có thể triển khai tiếp)")


elif menu == "Xem danh sách bác sĩ":
    st.title("📋 Danh sách bác sĩ")
    # mapping tới các site con (cập nhật host/instance nếu cần)
    site_conns = {
        1: "DRIVER={ODBC Driver 17 for SQL Server};SERVER=LAPTOP-21LUI0VE\MSQLSERVER1;DATABASE=DKLH;UID=saa;PWD=12",
        2: "DRIVER={ODBC Driver 17 for SQL Server};SERVER=LAPTOP-21LUI0VE\MSQLSERVER2;DATABASE=DKLH;UID=saa;PWD=12",
        3: "DRIVER={ODBC Driver 17 for SQL Server};SERVER=LAPTOP-21LUI0VE\MSQLSERVER3;DATABASE=DKLH;UID=saa;PWD=12",
    }
    try:
        results = []
        connection_errors = []

        # BENHVIEN: hiển thị danh sách bác sĩ ở tất cả các site con (gộp)
        if app_role == "BENHVIEN":
            for pk, conn_str in site_conns.items():
                try:
                    conn_remote = pyodbc.connect(conn_str, timeout=5)
                    cur_remote = conn_remote.cursor()
                    cur_remote.execute("SELECT [BS.ID], HoTen, Email, [PK.ID], [K.ID], ChucVu FROM BACSI ORDER BY [BS.ID]")
                    cols = [c[0] for c in cur_remote.description] if cur_remote.description else []
                    for r in cur_remote.fetchall():
                        # normalise row to dict using column names
                        rowd = dict(zip(cols, r))
                        # mark which site this row came from (helps traceability)
                        rowd.setdefault('SourcePK', pk)
                        results.append(rowd)
                    conn_remote.close()
                except Exception as e:
                    connection_errors.append(f"PK={pk}: {e}")

            if results:
                df_docs = pd.DataFrame(results)
                st.dataframe(df_docs, use_container_width=True)
            else:
                st.info("Không lấy được danh sách bác sĩ từ các site con. Kiểm tra kết nối đến các site.")
                for err in connection_errors:
                    st.sidebar.warning(err)

        # PHONGKHAM: chỉ hiển thị bác sĩ trong site con chứa PK.ID của user
        elif app_role == "PHONGKHAM":
            if pk_id is None:
                st.warning("Không xác định PK.ID cho user. Liên hệ admin.")
            else:
                conn_str = site_conns.get(pk_id)
                if conn_str:
                    try:
                        conn_remote = pyodbc.connect(conn_str, timeout=5)
                        cur_remote = conn_remote.cursor()
                        cur_remote.execute("SELECT [BS.ID], HoTen, Email, [PK.ID], [K.ID], ChucVu FROM BACSI WHERE [PK.ID] = ? ORDER BY [BS.ID]", (pk_id,))
                        cols = [c[0] for c in cur_remote.description] if cur_remote.description else []
                        rows = [dict(zip(cols, r)) for r in cur_remote.fetchall()]
                        conn_remote.close()
                        if rows:
                            df_docs = pd.DataFrame(rows)
                            st.dataframe(df_docs, use_container_width=True)
                        else:
                            st.info("Không tìm thấy bác sĩ trong site con này.")
                    except Exception as e:
                        st.sidebar.warning(f"Không thể kết nối tới site con PK={pk_id}: {e}")
                        # fallback: thử lấy từ CSDL chính với filter PK.ID
                        try:
                            conn = connect_to_db(); cur = conn.cursor()
                            cur.execute("SELECT [BS.ID], HoTen, Email, [PK.ID], [K.ID], ChucVu FROM BACSI WHERE [PK.ID] = ? ORDER BY [BS.ID]", (pk_id,))
                            cols = [c[0] for c in cur.description] if cur.description else []
                            rows = [dict(zip(cols, r)) for r in cur.fetchall()]
                            conn.close()
                            if rows:
                                df_docs = pd.DataFrame(rows)
                                st.dataframe(df_docs, use_container_width=True)
                            else:
                                st.info("Không tìm thấy bác sĩ trong CSDL chính cho PK này.")
                        except Exception as e2:
                            st.error(f"Lỗi khi truy vấn fallback CSDL chính: {e2}")
                else:
                    st.warning("Không có cấu hình site con cho PK.ID này.")

        else:
            st.warning("Bạn không có quyền truy cập chức năng này.")

    except Exception as e:
        st.error(f"Lỗi khi truy vấn danh sách bác sĩ: {e}")


