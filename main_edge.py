import os
import sys
import time
from selenium import webdriver
from selenium.webdriver.common.by import By
import pandas as pd
from datetime import datetime, timedelta
from subprocess import Popen

def check_inbox():
    # 実行中のファイル（exe or py）からディレクトリを取得
    if getattr(sys, 'frozen', False):
        base_dir = os.path.dirname(sys.executable)  # exeの場所
    else:
        base_dir = os.path.dirname(os.path.abspath(__file__))  # py実行時

    user_data_dir = os.path.join(base_dir, "UserData")
    summry_path = os.path.join(base_dir, "summry.csv")
    result_path = os.path.join(base_dir, "result.csv")

    if not os.path.exists(user_data_dir):
        os.makedirs(user_data_dir)
        print(f"新しいユーザーデータフォルダを作成しました: {user_data_dir}")

    edge_options = webdriver.EdgeOptions()
    edge_options.add_argument(f"user-data-dir={user_data_dir}")
    edge_options.add_argument("--no-first-run")
    edge_options.add_argument("--no-default-browser-check")
    edge_options.add_argument("--start-maximized")
    edge_options.add_argument("--password-store=basic")

    driver = webdriver.Edge(options=edge_options)

    # summry.csv を読み込み（ここで FileNotFound を防止）
    if not os.path.exists(summry_path):
        print(f"エラー: summry.csv が見つかりません。\n{summry_path}")
        driver.quit()
        return

    df = pd.read_csv(summry_path, encoding="cp932", dtype=str, on_bad_lines="skip")

    result_df = pd.DataFrame(columns=['法人名', '納付日', '税目', '税区分', '税額'])

    for index, row in df.iterrows():
        driver.get("https://login.e-tax.nta.go.jp/login/reception/loginCorporate")
        time.sleep(0.5)
        driver.execute_script("document.body.style.zoom='50%'")

        user_id_field = driver.find_element(By.CSS_SELECTOR, "#oStUserId")
        user_id_field.click()
        time.sleep(0.2)
        user_id_field.clear()
        time.sleep(0.2)
        user_id_field.send_keys(
            row['利用者識別番号'].replace(row['利用者識別番号'][0], "").replace(row['利用者識別番号'][-1], "")
        )
        time.sleep(0.2)

        password_field = driver.find_element(By.CSS_SELECTOR, "#oStPassword")
        password_field.click()
        time.sleep(0.2)
        password_field.clear()
        time.sleep(0.2)
        password_field.send_keys(row['パスワード'])
        time.sleep(0.2)

        login_button = driver.find_element(By.CSS_SELECTOR, "#anc02 > div.anc-box--01--one--body > div > button")
        login_button.click()
        time.sleep(4)

        if driver.current_url == "https://login.e-tax.nta.go.jp/login/reception/loginResult":
            driver.execute_script("document.body.style.zoom='50%'")
            time.sleep(2)
            driver.find_element(By.CSS_SELECTOR, "#skipForm > div.form-type-01--btn.mt-5 > button").click()
            time.sleep(4)

        one_month_ago = datetime.now() - timedelta(days=30)

        if driver.current_url == "https://mypage.e-tax.nta.go.jp/UF_MYP/WP200/FCSM20010/BL2001001_top.do":
            receipt_button = driver.find_element(By.CSS_SELECTOR, "#btn_ReceiptA")
            receipt_button.click()
            time.sleep(2)

            driver.execute_script("document.body.style.zoom='50%'")
            time.sleep(0.5)

            mails = driver.find_elements(By.CLASS_NAME, "folder-box--ls--one")

            for mail in mails:
                if len(mail.find_elements(By.CLASS_NAME, "ttl2")) > 0:
                    break
                else:
                    title = mail.find_element(By.CLASS_NAME, "ttl").text
                    print(row.get('法人名', ''))
                    print(title)
                    date = datetime.strptime(mail.find_element(By.CLASS_NAME, "date").text, "%Y/%m/%d")

                    if title == "ダイレクト納付完了通知" and date >= one_month_ago:
                        title_element = mail.find_element(By.CLASS_NAME, "ttl")
                        driver.execute_script("arguments[0].click();", title_element)
                        time.sleep(2)

                        window_handles = driver.window_handles
                        if len(window_handles) > 1:
                            driver.switch_to.window(window_handles[1])
                            time.sleep(0.5)
                        else:
                            print(f"警告: 新しいタブが開かれませんでした - {title}")
                            continue

                        driver.execute_script("document.body.style.zoom='50%'")
                        time.sleep(0.5)

                        info = driver.find_element(By.ID, "area_detail_info")
                        mail_contents = info.find_elements(By.TAG_NAME, "td")

                        tax_type = ""
                        tax_amount = ""
                        tax_category = ""

                        for mail_content in mail_contents:
                            content_text = mail_content.text
                            if content_text.endswith("税"):
                                tax_type = content_text
                            if content_text.endswith("円"):
                                tax_amount = content_text
                            if content_text.endswith("申告"):
                                tax_category = content_text
                            elif content_text == "":
                                tax_category = "その他"

                            if tax_type and tax_amount and tax_category:
                                result_df = pd.concat([result_df, pd.DataFrame({
                                    '法人名': [row.get('法人名', '')],
                                    '納付日': [date],
                                    '税目': [tax_type],
                                    '税区分': [tax_category],
                                    '税額': [tax_amount]
                                })], ignore_index=True)
                                tax_type = ""
                                tax_amount = ""
                                tax_category = ""

                        driver.close()
                        driver.switch_to.window(driver.window_handles[0])

            logout_button = driver.find_element(By.CSS_SELECTOR, "#btn_logout")
            logout_button.click()
            time.sleep(2)
        else:
            print(f"ログイン失敗: {row.get('法人名', '')}")

    driver.quit()
    result_df.to_csv(result_path, index=False, encoding="cp932")
    Popen([result_path], shell=True)
    print("完了しました！")

if __name__ == "__main__":
    check_inbox()