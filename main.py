import time
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
import pandas as pd
from datetime import datetime, timedelta

def check_inbox():
    # Chromeのオプション設定
    chrome_options = Options()
    chrome_options.add_argument("user-data-dir=C:\\Users\\yasud\\Documents\\Documents\\T担当\\SNその他\\N日報\\User Data")  # プロファイルのパスを指定

    # ChromeDriverの初期化
    driver = webdriver.Chrome(options=chrome_options)


    # CSVファイルの読み込み
    df = pd.read_csv(r"C:\MyPython\Check_Direct\summry.csv", encoding="cp932", dtype=str,on_bad_lines="skip")

    # 結果を保存するための空のDataFrameを作成
    result_df = pd.DataFrame(columns=['法人名', '納付日', '税目','税区分', '税額'])

    # DataFrameの各行に対して処理を行う
    for index, row in df.iterrows():
        # e-Taxのログインページにアクセス
        driver.get("https://login.e-tax.nta.go.jp/login/reception/loginCorporate")
        time.sleep(0.5)

        # ユーザーIDの入力
        user_id_field = driver.find_element(By.CSS_SELECTOR, "#oStUserId")
        user_id_field.click()
        time.sleep(0.2)
        user_id_field.clear()
        time.sleep(0.2)
        # DataFrameから利用者識別番号のうち、最初と最後の文字を除いて入力
        user_id_field.send_keys(
            row['利用者識別番号'].replace(row['利用者識別番号'][0], "").replace(row['利用者識別番号'][-1], ""))
        time.sleep(0.2)

        # パスワードの入力
        password_field = driver.find_element(By.CSS_SELECTOR, "#oStPassword")
        password_field.click()
        time.sleep(0.2)
        password_field.clear()
        time.sleep(0.2)
        # DataFrameからパスワードを取得
        password_field.send_keys(row['パスワード'])
        time.sleep(0.2)

        # ログインボタンのクリック
        login_button = driver.find_element(By.CSS_SELECTOR, "#anc02 > div.anc-box--01--one--body > div > button")
        login_button.click()
        time.sleep(4)
        
        if driver.current_url == "https://login.e-tax.nta.go.jp/login/reception/loginResult" :
            driver.execute_script("document.body.style.zoom='50%'")
            time.sleep(2)
            driver.find_element(By.CSS_SELECTOR, "#skipForm > div.form-type-01--btn.mt-5 > button").click()
            time.sleep(4)

        one_month_ago = datetime.now() - timedelta(days=30)

        # ログイン成功時の処理
        if driver.current_url == "https://mypage.e-tax.nta.go.jp/UF_MYP/WP200/FCSM20010/BL2001001_top.do":
            # 「受信通知一覧」ボタンをクリック
            receipt_button = driver.find_element(By.CSS_SELECTOR, "#btn_ReceiptA")
            receipt_button.click()
            time.sleep(2)

            # ブラウザの縮尺を50%にする
            driver.execute_script("document.body.style.zoom='50%'")
            time.sleep(0.5)

            # メールリストの取得
            mails = driver.find_elements(By.CLASS_NAME, "folder-box--ls--one")


            # 各メールの処理
            for mail in mails:
                # 日付とタイトルの取得
                if  len(mail.find_elements(By.CLASS_NAME, "ttl2")) > 0:
                    break
                else:
                    title = mail.find_element(By.CLASS_NAME, "ttl").text
                    print(row.get('法人名', ''))
                    print(title)
                    date = datetime.strptime(mail.find_element(By.CLASS_NAME, "date").text,"%Y/%m/%d")

                    # ダイレクト納付完了通知の場合かつ、日付が指定日以内だったら、処理を行う
                    if title == "ダイレクト納付完了通知" and date >= one_month_ago:

                        # タイトルをクリック（メール内容を表示）- JavaScriptを使用して確実にクリック
                        title_element = mail.find_element(By.CLASS_NAME, "ttl")
                        driver.execute_script("arguments[0].click();", title_element)
                        time.sleep(2)

                        window_handles = driver.window_handles
                        if len(window_handles) > 1:
                            driver.switch_to.window(window_handles[1])
                            time.sleep(0.5)
                        else:
                            print(f"警告: 新しいタブが開かれませんでした - {title}")
                            continue  # 次のメールに進む

                        # ブラウザの縮尺を50%にする
                        driver.execute_script("document.body.style.zoom='50%'")
                        time.sleep(0.5)

                        # ダイレクト納付完了通知の内容を取得
                        info = driver.find_element(By.ID, "area_detail_info")
                        mail_contents = info.find_elements(By.TAG_NAME, "td")

                        tax_type = ""  # 税目
                        tax_amount = ""  # 税額
                        tax_category = "" # 税区分

                        for mail_content in mail_contents:
                            content_text = mail_content.text

                            # 税目を抽出
                            if content_text.endswith("税"):
                                tax_type = content_text

                            # 税額を抽出
                            if content_text.endswith("円"):
                                tax_amount = content_text

                            if content_text.endswith("申告"):
                                tax_category = content_text
                            elif content_text == "":
                                tax_category = "その他"

                            if tax_type and tax_amount and tax_category:

                                # 結果DataFrameに行を追加
                                result_df = pd.concat([result_df, pd.DataFrame({
                                    '法人名': [row.get('法人名', '')],
                                    '納付日': [date],
                                    '税目': [tax_type],
                                    '税区分' : [tax_category],
                                    '税額': [tax_amount]
                                })], ignore_index=True)
                                tax_type = ""  # 税目
                                tax_amount = ""  # 税額
                                tax_category = ""  # 税区分

                        # タブを閉じて元のタブに戻る
                        driver.close()
                        driver.switch_to.window(driver.window_handles[0])

            # ログアウト処理
            logout_button = driver.find_element(By.CSS_SELECTOR, "#btn_logout")
            logout_button.click()
            time.sleep(2)
        else:
            # 失敗時の処理
            print(f"ログイン失敗: {row.get('法人名', '')}")

    # ブラウザを閉じる
    driver.quit()

    # 結果をCSVに保存
    result_df.to_csv(r"C:\MyPython\Check_Direct\result.csv", index=False, encoding="cp932")
    #結果のCSVを開く
    from subprocess import Popen
    Popen([r"C:\MyPython\Check_Direct\result.csv"], shell=True)
    print("完了しました！")

if __name__ == "__main__":
    check_inbox()