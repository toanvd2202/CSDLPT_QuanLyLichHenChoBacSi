import streamlit as st
import pyodbc

# ——— Cấu hình kết nối SQL Server ———
def connect_to_db():
    return pyodbc.connect(
        "DRIVER={ODBC Driver 17 for SQL Server};"
        "SERVER=localhost,14330;"
        "DATABASE=DKLH;"
        "UID=saa;"
        "PWD=12"
    )

# Ket noi site con theo PK.ID
site_conns = {
    1: "DRIVER={ODBC Driver 17 for SQL Server};SERVER=LAPTOP-21LUI0VE\MSQLSERVER1;DATABASE=DKLH;UID=saa;PWD=12",
    2: "DRIVER={ODBC Driver 17 for SQL Server};SERVER=LAPTOP-21LUI0VE\MSQLSERVER2;DATABASE=DKLH;UID=saa;PWD=12",
    3: "DRIVER={ODBC Driver 17 for SQL Server};SERVER=LAPTOP-21LUI0VE\MSQLSERVER3;DATABASE=DKLH;UID=saa;PWD=12",
}

def connect_to_branch(pk_id):
    if pk_id in site_conns:
        return pyodbc.connect(site_conns[pk_id])
    return None

# ——— Hàm kiểm tra đăng nhập ———
def check_login(email, bs_id, pk_id):
    try:
        conn = connect_to_db()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM BACSI WHERE Email = ? AND [BS.ID] = ? AND [PK.ID] = ?",
            (email, bs_id, pk_id)
        )
        return cursor.fetchone()
    except Exception as e:
        st.error(f"❌ Lỗi kết nối CSDL: {e}")
        return None

# Ham chen bac si vao CSDL
def insert_doctor(conn, bs_id, bn_id, pk_id, k_id, ho_ten, email, sdt, chuc_vu, tuoi, khoa):
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO BACSI ([BS.ID],[BN.ID],[PK.ID],[K.ID],HoTen,Email,SDT,ChucVu,Tuoi,Khoa)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (bs_id, bn_id, pk_id, k_id, ho_ten, email, sdt, chuc_vu, tuoi, khoa))
    conn.commit()

# Dang ky bac si va dong bo site chu + site con
def register_doctor(bs_id, bn_id, pk_id, k_id, ho_ten, email, sdt, chuc_vu, tuoi, khoa):
    try:
        # Luu o site chu
        main_conn = connect_to_db()
        insert_doctor(main_conn, bs_id, bn_id, pk_id, k_id, ho_ten, email, sdt, chuc_vu, tuoi, khoa)
        main_conn.close()

        #Luu o site con
        branch_conn = connect_to_branch(pk_id)
        if branch_conn is None:
            return False, f"❌ Không tìm thấy site con cho PK.ID = {pk_id}"
        insert_doctor(branch_conn, bs_id, bn_id, pk_id, k_id, ho_ten, email, sdt, chuc_vu, tuoi, khoa)
        branch_conn.close()

        return True, "✅ Đăng ký và đồng bộ thành công!"
    except Exception as e:
        return False, f"❌ Lỗi: {e}"

# ——— Giao diện đăng nhập ———
def login_page():
    st.title("🔐 Đăng nhập bác sĩ")
    st.write("Giao diện đăng nhập cho bác sĩ trong hệ thống phân tán đặt lịch hẹn")

    phong_kham_map = {"Thủ Đức": 1, "Bình Thạnh": 2, "Bình Tân": 3}
    # phong_kham = st.selectbox("Chọn phòng khám", ["Thủ Đức", "Bình Thạnh", "Bình Tân"])
    phong_kham = st.selectbox("Chọn phòng khám", list(phong_kham_map.keys()))
    email = st.text_input("Email đăng nhập")
    bs_id = st.text_input("Mã bác sĩ (BS.ID)", type="password")

    if st.button("Đăng nhập"):
        # 1) Kiểm tra nhập đủ
        if not email or not bs_id:
            st.warning("⚠️ Vui lòng nhập cả chi nhánh, email và mã BS.ID.")
            return

        # 2) Chuyển bs_id thành số nguyên
        try:
            bs_id_int = int(bs_id)
        except ValueError:
            st.error("⚠️ Mã bác sĩ phải là số nguyên.")
            return

        # 3) Kiểm tra thông tin
        pk_id = phong_kham_map[phong_kham]
        user = check_login(email, bs_id_int, pk_id)
        if user:
            # 4) Đăng nhập thành công → chuyển page
            st.success("✅ Đăng nhập thành công! Đang chuyển hướng...")
            st.session_state.logged_in = True
            st.session_state.user_email = email
            # Thay vì experimental_rerun(), chúng ta dùng switch_page
            st.query_params  # để đảm bảo state được lưu
            st.switch_page("1_Dashboard")      # ← tên file trong pages/ (bỏ .py)
        else:
            st.error("❌ Email hoặc mã bác sĩ không đúng.")

# Giao dienj dang ky bac si moi
def register_page():
    st.subheader("🆕 Đăng ký bác sĩ mới")
    pk_id = st.selectbox("Chọn PK.ID (1=Thủ Đức, 2=Bình Thạnh, 3=Bình Tân)", [1, 2, 3])
    bs_id = st.number_input("Mã bác sĩ (BS.ID)", min_value=1)
    bn_id = st.number_input("BN.ID (nếu chưa có nhập 0)", min_value=0)
    k_id = st.number_input("K.ID", min_value=0)
    ho_ten = st.text_input("Họ tên")
    email = st.text_input("Email")
    sdt = st.text_input("Số điện thoại")
    chuc_vu = st.text_input("Chức vụ")
    tuoi = st.number_input("Tuổi", min_value=18, max_value=100)
    khoa = st.text_input("Khoa")

    if st.button("Đăng ký"):
        if not(ho_ten and email and sdt and chuc_vu and khoa):
            st.warning("⚠️ Vui lòng nhập đầy đủ thông tin.")
            return
        ok, msg = register_doctor(bs_id, bn_id, pk_id, k_id, ho_ten, email, sdt, chuc_vu, tuoi, khoa)
        if ok:
            st.success(msg)
        else:
            st.error(msg)

# ——— Main ———
def main():
    if "logged_in" not in st.session_state:
        st.session_state.logged_in = False

    menu = st.radio("Chọn chức năng", ["Đăng nhập", "Đăng ký bác sĩ mới"])

    # if not st.session_state.logged_in:
    #     login_page()
    # else:
    #     # Nếu vô tình reload mà vẫn đang logged_in thì chuyển luôn
    #     st.switch_page("pages/1_Dashboard.py")

    if menu == "Đăng nhập":
        if not st.session_state.logged_in:
            login_page()
        else:
            st.switch_page("pages/1_Dashboard.py")
    else:
        register_page()

if __name__ == "__main__":
    main()
