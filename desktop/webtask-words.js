// The words of the safety rules of web tasks (webtask-core.js) for the interface languages added in 2.7: Arabic,
// Persian (as \u escapes, docs/RULES.md R2), Chinese and Japanese. The words of the first six are in webtask-core.js.
// Arabic and Persian: whole words, in any of their spellings (fold). Chinese and Japanese have no spaces: any place in
// the label counts, after the harmless phrases are taken out ("publication date" is not "publish").

// one spelling for comparing: case (also the Turkish i), width, Arabic marks, letter variants and joiners
function fold(s) {
  return String(s || '').normalize('NFKC').toLowerCase().normalize('NFC')
    .replace(/[‘’ʼ]/g, "'").replace(/i̇/g, 'i').replace(/ı/g, 'i')
    .replace(/[\u064b-\u065f\u0670\u0640­​‍-‏⁠\u061c]/g, '')
    .replace(/[\u0622\u0623\u0625\u0671]/g, '\u0627').replace(/[\u0649\u06cc\u0626]/g, '\u064a').replace(/\u06a9/g, '\u0643').replace(/[\u0629\u06c0]/g, '\u0647').replace(/\u0624/g, '\u0648')
    .replace(/[\s‌]+/g, ' ').trim();
}

// in front of an Arabic word: "and", "so", "for", "the"
const AR_PREFIX = '(?:[\u0648\u0641])?(?:[\u0628\u0644])?(?:\u0627\u0644)?';

const RISKY_AR = ['\u0634\u0631\u0627\u0621', '\u0627\u0634\u062a\u0631', '\u0627\u0634\u062a\u0631\u064a', '\u0627\u062f\u0641\u0639', '\u062f\u0641\u0639', '\u0633\u062f\u0627\u062f', '\u0633\u062f\u062f', '\u0627\u0637\u0644\u0628', '\u0625\u062a\u0645\u0627\u0645 \u0627\u0644\u0637\u0644\u0628', '\u062a\u0642\u062f\u064a\u0645 \u0627\u0644\u0637\u0644\u0628', '\u062a\u0642\u062f\u064a\u0645 \u0637\u0644\u0628', '\u0627\u062d\u062c\u0632', '\u062d\u062c\u0632', '\u062a\u0623\u0643\u064a\u062f', '\u0623\u0643\u062f', '\u0625\u0631\u0633\u0627\u0644', '\u0623\u0631\u0633\u0644', '\u0627\u0631\u0633\u0627\u0644', '\u0625\u0631\u0633\u0644', '\u0646\u0634\u0631', '\u0627\u0646\u0634\u0631', '\u062d\u0630\u0641', '\u0627\u062d\u0630\u0641',
  '\u0625\u0632\u0627\u0644\u0629', '\u0625\u0644\u063a\u0627\u0621 \u0627\u0644\u0637\u0644\u0628', '\u0625\u0644\u063a\u0627\u0621 \u0627\u0644\u062d\u062c\u0632', '\u0625\u0644\u063a\u0627\u0621 \u0627\u0644\u0627\u0634\u062a\u0631\u0627\u0643', '\u0627\u0634\u062a\u0631\u0643', '\u0627\u0634\u062a\u0631\u0627\u0643', '\u0625\u0646\u0634\u0627\u0621 \u062d\u0633\u0627\u0628', '\u062d\u0633\u0627\u0628 \u062c\u062f\u064a\u062f', '\u062a\u062d\u0648\u064a\u0644', '\u062a\u0628\u0631\u0639', '\u062a\u0648\u0642\u064a\u0639', '\u062a\u0642\u062f\u064a\u0645'];
const RISKY_FA = ['\u062e\u0631\u06cc\u062f', '\u0628\u062e\u0631\u06cc\u062f', '\u0628\u062e\u0631', '\u0633\u0641\u0627\u0631\u0634', '\u067e\u0631\u062f\u0627\u062e\u062a', '\u062a\u0633\u0648\u06cc\u0647', '\u062a\u0633\u0648\u06cc\u0647 \u062d\u0633\u0627\u0628', '\u0631\u0632\u0631\u0648', '\u062a\u0623\u06cc\u06cc\u062f', '\u062a\u0627\u06cc\u06cc\u062f', '\u062b\u0628\u062a', '\u062b\u0628\u062a \u0646\u0627\u0645', '\u0627\u0631\u0633\u0627\u0644', '\u0628\u0641\u0631\u0633\u062a', '\u0628\u0641\u0631\u0633\u062a\u06cc\u062f', '\u0641\u0631\u0633\u062a\u0627\u062f\u0646', '\u0627\u0646\u062a\u0634\u0627\u0631', '\u0645\u0646\u062a\u0634\u0631', '\u062d\u0630\u0641', '\u067e\u0627\u06a9 \u06a9\u0631\u062f\u0646', '\u0644\u063a\u0648 \u0633\u0641\u0627\u0631\u0634', '\u0644\u063a\u0648 \u0631\u0632\u0631\u0648',
  '\u0644\u063a\u0648 \u0627\u0634\u062a\u0631\u0627\u06a9', '\u0639\u0636\u0648\u06cc\u062a', '\u0627\u0634\u062a\u0631\u0627\u06a9', '\u0627\u0646\u062a\u0642\u0627\u0644', '\u0627\u0646\u062a\u0642\u0627\u0644 \u0648\u062c\u0647', '\u0648\u0627\u0631\u06cc\u0632', '\u06a9\u0645\u06a9 \u0645\u0627\u0644\u06cc', '\u0627\u0645\u0636\u0627', '\u062f\u0631\u062e\u0648\u0627\u0633\u062a'];
RISKY_AR.push('\u0623\u0643\u0645\u0644 \u0627\u0644\u0637\u0644\u0628', '\u0623\u0643\u0645\u0644 \u0627\u0644\u0634\u0631\u0627\u0621', '\u0625\u0643\u0645\u0627\u0644 \u0627\u0644\u0637\u0644\u0628', '\u0625\u0643\u0645\u0627\u0644 \u0627\u0644\u0634\u0631\u0627\u0621', '\u0627\u0643\u0645\u0627\u0644 \u0627\u0644\u0637\u0644\u0628', '\u0627\u0643\u0645\u0627\u0644 \u0627\u0644\u0634\u0631\u0627\u0621', '\u0625\u062a\u0645\u0627\u0645 \u0627\u0644\u0634\u0631\u0627\u0621', '\u0627\u062a\u0645\u0627\u0645 \u0627\u0644\u0634\u0631\u0627\u0621', '\u0625\u062a\u0645\u0627\u0645 \u0627\u0644\u062f\u0641\u0639', '\u0623\u062a\u0645\u0645 \u0627\u0644\u0637\u0644\u0628', '\u062a\u0623\u0643\u064a\u062f \u0627\u0644\u0637\u0644\u0628', '\u062a\u0623\u0643\u064a\u062f \u0627\u0644\u0634\u0631\u0627\u0621', '\u062a\u0623\u0643\u064a\u062f \u0627\u0644\u062f\u0641\u0639', '\u0627\u0644\u0645\u062a\u0627\u0628\u0639\u0629 \u0625\u0644\u0649 \u0627\u0644\u062f\u0641\u0639', '\u0627\u0644\u0627\u0646\u062a\u0642\u0627\u0644 \u0625\u0644\u0649 \u0627\u0644\u062f\u0641\u0639', '\u0627\u0634\u062a\u0631\u064a \u0627\u0644\u0622\u0646', '\u0627\u0634\u062a\u0631 \u0627\u0644\u0622\u0646', '\u0623\u0634\u062a\u0631\u064a', '\u0633\u062f\u0627\u062f', '\u062a\u0633\u062f\u064a\u062f', '\u0627\u062f\u0641\u0639\u064a', '\u0627\u062d\u062c\u0632\u064a', '\u0627\u0637\u0644\u0628\u064a', '\u0623\u0637\u0644\u0628', '\u062a\u062c\u062f\u064a\u062f \u0627\u0644\u0627\u0634\u062a\u0631\u0627\u0643', '\u062c\u062f\u062f \u0627\u0644\u0627\u0634\u062a\u0631\u0627\u0643', '\u062a\u0631\u0642\u064a\u0629', '\u0634\u062d\u0646 \u0627\u0644\u0631\u0635\u064a\u062f', '\u0625\u064a\u062f\u0627\u0639', '\u0633\u062d\u0628', '\u062a\u0628\u0631\u0639 \u0627\u0644\u0622\u0646', '\u062a\u0628\u0631\u0639\u0648\u0627', '\u0648\u0642\u0651\u0639', '\u062a\u0648\u0642\u064a\u0639 \u0627\u0644\u0639\u0642\u062f', '\u062d\u0648\u0627\u0644\u0629', '\u062d\u0648\u0651\u0644', '\u0627\u0628\u0639\u062b', '\u0623\u0631\u0633\u0644\u064a', '\u0627\u0646\u0634\u0631', '\u0625\u0644\u063a\u0627\u0621 \u0627\u0644\u0639\u0642\u062f', '\u0641\u0633\u062e \u0627\u0644\u0639\u0642\u062f', '\u0634\u0631\u0627\u0621 \u0645\u0628\u0627\u0634\u0631');
RISKY_FA.push('\u062e\u0631\u06cc\u062f\u0646', '\u062e\u0631\u06cc\u062f \u06a9\u0646\u06cc\u062f', '\u0628\u062e\u0631\u06cc\u062f', '\u062e\u0631\u06cc\u062f \u0646\u0647\u0627\u06cc\u06cc', '\u0646\u0647\u0627\u06cc\u06cc \u06a9\u0631\u062f\u0646', '\u0646\u0647\u0627\u06cc\u06cc\u200c\u0633\u0627\u0632\u06cc', '\u062a\u06a9\u0645\u06cc\u0644 \u062e\u0631\u06cc\u062f', '\u062a\u06a9\u0645\u06cc\u0644 \u0633\u0641\u0627\u0631\u0634', '\u0627\u062a\u0645\u0627\u0645 \u062e\u0631\u06cc\u062f', '\u062b\u0628\u062a \u0646\u0647\u0627\u06cc\u06cc', '\u0633\u0641\u0627\u0631\u0634 \u062f\u0647\u06cc\u062f', '\u0633\u0641\u0627\u0631\u0634 \u0628\u062f\u0647', '\u0633\u0641\u0627\u0631\u0634 \u0645\u06cc\u200c\u062f\u0647\u0645', '\u067e\u0631\u062f\u0627\u062e\u062a \u06a9\u0646\u06cc\u062f', '\u067e\u0631\u062f\u0627\u062e\u062a \u06a9\u0646', '\u067e\u0631\u062f\u0627\u062e\u062a\u0646', '\u067e\u0631\u062f\u0627\u062e\u062a \u0646\u0647\u0627\u06cc\u06cc', '\u0628\u067e\u0631\u062f\u0627\u0632\u06cc\u062f', '\u0645\u06cc\u200c\u067e\u0631\u062f\u0627\u0632\u0645', '\u062f\u0631\u06af\u0627\u0647 \u067e\u0631\u062f\u0627\u062e\u062a', '\u062a\u0633\u0648\u06cc\u0647\u200c\u062d\u0633\u0627\u0628', '\u0631\u0632\u0631\u0648 \u06a9\u0646\u06cc\u062f', '\u0631\u0632\u0631\u0648 \u06a9\u0646', '\u062a\u0627\u06cc\u06cc\u062f \u0648 \u067e\u0631\u062f\u0627\u062e\u062a', '\u062a\u0623\u06cc\u06cc\u062f \u0646\u0647\u0627\u06cc\u06cc', '\u0627\u0631\u0633\u0627\u0644 \u06a9\u0646\u06cc\u062f', '\u0627\u0631\u0633\u0627\u0644 \u06a9\u0646', '\u0628\u0641\u0631\u0633\u062a\u06cc\u062f', '\u0645\u0646\u062a\u0634\u0631 \u06a9\u0646\u06cc\u062f', '\u062d\u0630\u0641 \u06a9\u0646\u06cc\u062f', '\u062d\u0630\u0641 \u06a9\u0646', '\u067e\u0627\u06a9 \u06a9\u0646\u06cc\u062f', '\u062b\u0628\u062a\u200c\u0646\u0627\u0645 \u06a9\u0646\u06cc\u062f', '\u0639\u0636\u0648 \u0634\u0648\u06cc\u062f', '\u0645\u0634\u062a\u0631\u06a9 \u0634\u0648\u06cc\u062f', '\u0627\u0634\u062a\u0631\u0627\u06a9 \u0628\u06af\u06cc\u0631\u06cc\u062f', '\u062a\u0645\u062f\u06cc\u062f', '\u062a\u0645\u062f\u06cc\u062f \u0627\u0634\u062a\u0631\u0627\u06a9', '\u0627\u0631\u062a\u0642\u0627', '\u0627\u0631\u062a\u0642\u0627\u06cc \u062d\u0633\u0627\u0628', '\u0627\u0641\u0632\u0627\u06cc\u0634 \u0627\u0639\u062a\u0628\u0627\u0631', '\u0634\u0627\u0631\u0698 \u062d\u0633\u0627\u0628', '\u0634\u0627\u0631\u0698 \u06a9\u06cc\u0641 \u067e\u0648\u0644', '\u0628\u0631\u062f\u0627\u0634\u062a \u0648\u062c\u0647', '\u06a9\u0627\u0631\u062a \u0628\u0647 \u06a9\u0627\u0631\u062a', '\u062d\u0648\u0627\u0644\u0647', '\u0627\u0647\u062f\u0627', '\u0627\u0645\u0636\u0627 \u06a9\u0646\u06cc\u062f', '\u0627\u0645\u0636\u0627\u06cc \u0642\u0631\u0627\u0631\u062f\u0627\u062f', '\u0628\u0633\u062a\u0646 \u0642\u0631\u0627\u0631\u062f\u0627\u062f', '\u0641\u0633\u062e', '\u0641\u0633\u062e \u0642\u0631\u0627\u0631\u062f\u0627\u062f', '\u062f\u0631\u062e\u0648\u0627\u0633\u062a \u062f\u0647\u06cc\u062f', '\u062d\u0633\u0627\u0628 \u0628\u0633\u0627\u0632', '\u0633\u0627\u062e\u062a \u062d\u0633\u0627\u0628', '\u0627\u06cc\u062c\u0627\u062f \u062d\u0633\u0627\u0628', '\u062e\u0631\u06cc\u062f\u0627\u0631\u06cc');
const RISKY_ZH = ['购买', '購買', '立即购', '立即買', '下单', '下單', '订购', '訂購', '支付', '付款', '结账', '結帳', '结算', '預訂', '预订', '预定', '预约', '預約', '确认', '確認', '确定', '提交', '发送', '發送', '发布', '發布', '发表', '删除', '刪除', '移除',
  '注册', '註冊', '订阅', '訂閱', '退订', '取消订单', '申请', '申請', '转账', '轉帳', '汇款', '报名', '签署', '续费', '充值', '打赏', '捐款', '发帖', '寄出'];
const RISKY_JA = ['購入', '買う', '注文', '支払', '決済', '予約', '確定', '送信', '送る', '投稿', '公開する', '削除', '登録', '申し込', '申込', '振込', '振り込', '送金', '解約', '退会', '応募', '申請', '課金', '寄付', 'レジに進む', '署名', '提出', '同意して', 'キャンセルする'];
RISKY_ZH.push('买下', '購物車結算', '立刻买', '马上买', '马上抢', '立即抢购', '抢购', '下訂單', '送出订单', '送出訂單', '去支付', '確認支付', '确认支付', '付费', '付費', '缴费', '繳費', '買單', '买单', '结账', '續費', '續約', '续约', '开通', '開通', '升级套餐', '升級方案', '充值', '儲值', '提现', '提現', '轉賬', '匯款', '捐贈', '捐赠', '签约', '簽約', '簽署', '發佈', '發表', '寄送', '傳送', '刪掉', '删掉', '註銷', '取消訂單', '取消預訂', '退訂', '報名', '立即报名', '加入会员', '加入會員');
RISKY_JA.push('購入手続き', 'ご購入', 'ご注文', 'お支払', 'お支払い', '支払う', '払う', '注文する', '注文を', '予約する', 'ご予約', '決定する', '契約する', '契約を', '申し込む', 'お申し込み', '申込み', '加入する', '入会', '登録する', '会員になる', 'アップグレード', 'チャージ', '出金', '入金', '送金する', '募金', 'サインする', '署名する', '消去', '取り消す', 'キャンセルを確定', '購読する', '定期購入');
// taken out of a label before the Chinese and Japanese words are looked for
const HARMLESS_CJK = ['公開日', '公開範囲', '更新日', '更新履歴', '登録者数', '予約可能', '完了しました', '契約内容', '支付宝帮助', '结账说明', '升级说明', '支付方式', '付款方式', '注册商标', '发布时间', '发布日期', '发布者', '已发送', '购买记录', '預訂須知', '预订须知', '投稿日', '投稿者', '注文履歴', '購入履歴', '予約状況', '支払い方法', '支払方法', '登録商標', '送信済み', '登録日'];

const SECRET = ['密码', '密碼', '口令', '验证码', '驗證碼', '校验码', '动态码', '银行卡', '信用卡', '卡号', '卡號', '银行账号', '安全码', '身份证', '护照', '護照',
  'パスワード', '暗証番号', '認証コード', '確認コード', 'ワンタイム', 'カード番号', 'クレジットカード', 'セキュリティコード', 'マイナンバー', 'パスポート', '口座番号',
  '\u0643\u0644\u0645\u0629 \u0627\u0644\u0645\u0631\u0648\u0631', '\u0643\u0644\u0645\u0629 \u0627\u0644\u0633\u0631', '\u0627\u0644\u0631\u0642\u0645 \u0627\u0644\u0633\u0631\u064a', '\u0631\u0642\u0645 \u0633\u0631\u064a', '\u0631\u0645\u0632 \u0627\u0644\u062a\u062d\u0642\u0642', '\u0631\u0645\u0632 \u0627\u0644\u062a\u0623\u0643\u064a\u062f', '\u0631\u0645\u0632 \u0627\u0644\u0623\u0645\u0627\u0646', '\u0631\u0642\u0645 \u0627\u0644\u0628\u0637\u0627\u0642\u0629', '\u0628\u0637\u0627\u0642\u0629 \u0627\u0644\u0627\u0626\u062a\u0645\u0627\u0646', '\u0628\u0637\u0627\u0642\u0629 \u0627\u0626\u062a\u0645\u0627\u0646', '\u0622\u064a\u0628\u0627\u0646', '\u0631\u0642\u0645 \u0627\u0644\u062d\u0633\u0627\u0628', '\u062c\u0648\u0627\u0632 \u0627\u0644\u0633\u0641\u0631', '\u0631\u0642\u0645 \u0627\u0644\u0647\u0648\u064a\u0629',
  '\u0631\u0645\u0632 \u0639\u0628\u0648\u0631', '\u0631\u0645\u0632 \u0648\u0631\u0648\u062f', '\u0631\u0645\u0632 \u062f\u0648\u0645', '\u0631\u0645\u0632 \u067e\u0648\u06cc\u0627', '\u06af\u0630\u0631\u0648\u0627\u0698\u0647', '\u06a9\u0644\u0645\u0647 \u0639\u0628\u0648\u0631', '\u0634\u0645\u0627\u0631\u0647 \u06a9\u0627\u0631\u062a', '\u06a9\u062f \u062a\u0623\u06cc\u06cc\u062f', '\u06a9\u062f \u062a\u0627\u06cc\u06cc\u062f', '\u06a9\u062f \u0627\u0645\u0646\u06cc\u062a\u06cc', '\u0634\u0645\u0627\u0631\u0647 \u0634\u0628\u0627', '\u0634\u0645\u0627\u0631\u0647 \u062d\u0633\u0627\u0628', '\u06a9\u062f \u0645\u0644\u06cc', '\u06af\u0630\u0631\u0646\u0627\u0645\u0647'];

SECRET.push('有效期', '卡片有效期', '持卡人', '持卡人姓名', '安全码', '安全碼', '背面三码', '卡背面', '簽名欄', '信用卡號', '銀行帳號', '银行卡号', '开户行', '帳號密碼', '账户密码', '支付密码', '交易密码', '动态口令', '短信验证码', '身分證', '身份證', '社保号', '税号', '有効期限', 'カード名義', '名義人', 'セキュリティ番号', '裏面', '銀行口座', '支店番号', '口座名義', 'ログインパスワード', '取引パスワード', 'ワンタイムパスワード', '個人番号', '免許証番号', '\u062a\u0627\u0631\u064a\u062e \u0627\u0644\u0627\u0646\u062a\u0647\u0627\u0621', '\u062a\u0627\u0631\u064a\u062e \u0627\u0646\u062a\u0647\u0627\u0621 \u0627\u0644\u0628\u0637\u0627\u0642\u0629', '\u0627\u0633\u0645 \u062d\u0627\u0645\u0644 \u0627\u0644\u0628\u0637\u0627\u0642\u0629', '\u0635\u0627\u062d\u0628 \u0627\u0644\u0628\u0637\u0627\u0642\u0629', '\u0627\u0644\u0627\u0633\u0645 \u0639\u0644\u0649 \u0627\u0644\u0628\u0637\u0627\u0642\u0629', '\u0631\u0645\u0632 \u0627\u0644\u0627\u0645\u0627\u0646', '\u0631\u0645\u0632 \u0627\u0644\u062a\u062d\u0642\u0642', '\u0631\u0645\u0632 \u0633\u0631\u064a', '\u0643\u0644\u0645\u0629 \u0633\u0631', '\u0643\u0644\u0645\u0629 \u0645\u0631\u0648\u0631', '\u0631\u0645\u0632 \u0627\u0644\u0645\u0631\u0648\u0631', '\u0627\u0644\u0631\u0642\u0645 \u0627\u0644\u0633\u0631\u064a', '\u0631\u0642\u0645 \u0627\u0644\u0628\u0637\u0627\u0642\u0629', '\u0631\u0642\u0645 \u0627\u0644\u0627\u064a\u0628\u0627\u0646', '\u0631\u0642\u0645 \u0627\u0644\u0622\u064a\u0628\u0627\u0646', '\u0627\u0644\u062d\u0633\u0627\u0628 \u0627\u0644\u0628\u0646\u0643\u064a', '\u0631\u0642\u0645 \u0627\u0644\u062d\u0633\u0627\u0628', '\u0631\u0645\u0632 \u0644\u0645\u0631\u0629 \u0648\u0627\u062d\u062f\u0629', '\u0627\u0644\u0631\u0642\u0645 \u0627\u0644\u0642\u0648\u0645\u064a', '\u0631\u0642\u0645 \u0627\u0644\u0627\u0642\u0627\u0645\u0629', '\u0631\u0642\u0645 \u0627\u0644\u0636\u0645\u0627\u0646', '\u0631\u0645\u0632 \u06a9\u0627\u0631\u062a', '\u0631\u0645\u0632 \u0627\u06cc\u0646\u062a\u0631\u0646\u062a\u06cc', '\u0631\u0645\u0632 \u067e\u0648\u06cc\u0627', '\u0631\u0645\u0632 \u06cc\u06a9\u0628\u0627\u0631 \u0645\u0635\u0631\u0641', '\u0631\u0645\u0632 \u062f\u0648\u0645', '\u06af\u0630\u0631 \u0648\u0627\u0698\u0647', '\u06a9\u0644\u0645\u0647 \u0631\u0645\u0632', '\u067e\u0633\u0648\u0631\u062f', '\u0634\u0645\u0627\u0631\u0647 \u06a9\u0627\u0631\u062a', '\u0634\u0645\u0627\u0631\u0647 \u0634\u0627\u0646\u0632\u062f\u0647 \u0631\u0642\u0645\u06cc', '\u06a9\u062f \u0627\u0645\u0646\u06cc\u062a\u06cc', '\u06a9\u062f cvv2', 'cvv2', '\u062a\u0627\u0631\u06cc\u062e \u0627\u0646\u0642\u0636\u0627', '\u0627\u0646\u0642\u0636\u0627\u06cc \u06a9\u0627\u0631\u062a', '\u0627\u0639\u062a\u0628\u0627\u0631 \u06a9\u0627\u0631\u062a', '\u0627\u0639\u062a\u0628\u0627\u0631 \u062a\u0627 (\u0645\u0627\u0647/\u0633\u0627\u0644)', '\u0646\u0627\u0645 \u0631\u0648\u06cc \u06a9\u0627\u0631\u062a', '\u062f\u0627\u0631\u0646\u062f\u0647 \u06a9\u0627\u0631\u062a', '\u0635\u0627\u062d\u0628 \u06a9\u0627\u0631\u062a', '\u0634\u0645\u0627\u0631\u0647 \u0634\u0628\u0627', '\u0634\u0645\u0627\u0631\u0647 \u062d\u0633\u0627\u0628', '\u062d\u0633\u0627\u0628 \u0628\u0627\u0646\u06a9\u06cc', '\u06a9\u062f \u06cc\u06a9\u0628\u0627\u0631 \u0645\u0635\u0631\u0641', '\u06a9\u062f \u067e\u06cc\u0627\u0645\u06a9', '\u06a9\u062f \u0648\u0631\u0648\u062f', '\u06a9\u062f \u062a\u0627\u06cc\u06cc\u062f', '\u06a9\u062f \u0641\u0639\u0627\u0644 \u0633\u0627\u0632\u06cc', '\u06a9\u062f \u0645\u0644\u06cc', '\u0634\u0645\u0627\u0631\u0647 \u0645\u0644\u06cc', '\u0634\u0645\u0627\u0631\u0647 \u0634\u0646\u0627\u0633\u0646\u0627\u0645\u0647', '\u0634\u0645\u0627\u0631\u0647 \u06af\u0630\u0631\u0646\u0627\u0645\u0647');
// parts of other words too: only as a whole word
const SECRET_WHOLE = ['\u0631\u0645\u0632', '\u0634\u0628\u0627', '\u067e\u06cc\u0646'];

const words = (list, prefix = '') => new RegExp(`(?<![\\p{L}\\p{N}])${prefix}(?:${list.map((w) => fold(w).replace(/ /g, ' ?')).join('|')})(?![\\p{L}\\p{N}])`, 'u');
const RISKY_WORD = [words(RISKY_AR, AR_PREFIX), words(RISKY_FA)];
const RISKY_PART = [...RISKY_ZH, ...RISKY_JA].map(fold);
const HARMLESS = HARMLESS_CJK.map(fold);
const tight = (s) => fold(s).replace(/ /g, '');
const SECRET_PART = SECRET.map(tight);
const SECRET_WORD = words(SECRET_WHOLE);

function riskyWord(label) {
  const l = fold(label);
  if (RISKY_WORD.some((re) => re.test(l))) return true;
  const rest = HARMLESS.reduce((s, h) => s.split(h).join(' '), l);
  return RISKY_PART.some((w) => rest.includes(w));
}

function secretWord(label) {
  const l = tight(label);
  return SECRET_PART.some((w) => l.includes(w)) || SECRET_WORD.test(fold(label));
}

// The label of a switch between billing periods ("Pay yearly"): nothing but a period, words for paying and small words.
const PERIOD = new Set(['yearly', 'annually', 'annual', 'monthly', 'weekly', 'quarterly', 'per year', 'per month', 'jährlich', 'monatlich', 'wöchentlich', 'vierteljährlich', 'jahr', 'monat', 'jährliche', 'monatliche', 'jahreszahlung', 'monatszahlung', 'anual', 'anualmente', 'mensual', 'mensualmente', 'annuel', 'annuellement', 'mensuel', 'mensuellement', 'annuale', 'annualmente', 'mensile', 'mensilmente', 'yıllık', 'aylık', 'yıllık olarak', 'aylık olarak', '\u0633\u0646\u0648\u064a', '\u0633\u0646\u0648\u064a\u0627', '\u0634\u0647\u0631\u064a', '\u0634\u0647\u0631\u064a\u0627', '\u0627\u0644\u0633\u0646\u0648\u064a', '\u0627\u0644\u0634\u0647\u0631\u064a', '\u0633\u0646\u0648\u064a\u0629', '\u0634\u0647\u0631\u064a\u0629', '\u0633\u0627\u0644\u0627\u0646\u0647', '\u0645\u0627\u0647\u0627\u0646\u0647', '\u0633\u0627\u0644\u06cc\u0627\u0646\u0647', '\u0645\u0627\u0647\u06cc\u0627\u0646\u0647', '\u0647\u0641\u062a\u06af\u06cc'].flatMap((w) => fold(w).split(' ')));
const PERIOD_PAY = new Set([...PERIOD, ...['pay', 'paid', 'payment', 'billed', 'billing', 'bill', 'zahlen', 'zahlung', 'bezahlen', 'bezahlung', 'abrechnen', 'abrechnung', 'zahlweise', 'pagar', 'pago', 'facturación', 'facturado', 'payer', 'paiement', 'facturation', 'facturé', 'pagare', 'paga', 'pagamento', 'fatturazione', 'öde', 'ödeme', 'faturalandırma', 'faturalama', '\u062f\u0641\u0639', '\u0627\u0644\u062f\u0641\u0639', '\u0627\u062f\u0641\u0639', '\u0641\u0648\u062a\u0631\u0629', '\u0633\u062f\u0627\u062f', '\u067e\u0631\u062f\u0627\u062e\u062a', '\u0635\u0648\u0631\u062a\u200c\u062d\u0633\u0627\u0628', '\u0635\u0648\u0631\u062a\u062d\u0633\u0627\u0628', 'by', 'the', 'in', 'with', 'als', 'mit', 'pro', 'al', 'por', 'la', 'el', 'par', 'le', 'en', 'di', 'il', 'con', 'ile', 'olarak', '\u0628\u0647', '\u0635\u0648\u0631\u062a', '\u0628\u0634\u0643\u0644', 'per', 'once', 'a'].flatMap((w) => fold(w).split(' '))]);
const PERIOD_CJK = /^(?:按|每)?(?:年|月|季)(?:度|付|缴|繳|额|額|払い|払|額)?(?:支付|付款|付费|付費|付|缴费|计费|計費|结算|訂閱|订阅|プラン|のお支払い|支払い|で支払う|ごとの支払い|会員|会员)?$|^(?:支払い|お支払い)?(?:年間|月間|年額|月額|毎年|毎月)(?:払い|プラン|のお支払い|支払い)?$/;
function isPeriod(label) {
  const l = fold(label).replace(/[^\p{L}\p{N} ]+/gu, ' ').replace(/ +/g, ' ').trim();
  if (!l) return false;
  if (PERIOD_CJK.test(l.replace(/ /g, ''))) return true;
  const parts = l.split(' ');
  return parts.some((w) => PERIOD.has(w)) && parts.every((w) => PERIOD_PAY.has(w) || /^\d{1,2}$/.test(w));
}

// The whole label of a button that declines cookies. Only inside a cookie banner (webtask-page.js, consent): elsewhere
// "Reject" can refuse an offer or an invitation.
const DECLINE = new Set([
  // the usual consent tools (OneTrust, Cookiebot, Usercentrics, Didomi, CookieYes, Complianz, TrustArc, Iubenda, Osano)
  'Deny', 'Deny all', 'Disagree', 'Disagree and close', 'Do not accept', 'Do not consent', 'Reject non-essential', 'Reject optional cookies', 'Required only', 'Strictly necessary only', 'Functional only', 'Use necessary cookies only',
  'Verweigern', 'Nicht zustimmen', 'Ablehnen und schließen', 'Nicht zustimmen und schließen', 'Nur funktionale', 'Nur funktionale Cookies', 'Nur technisch notwendige', 'Optionale ablehnen',
  'Denegar', 'No aceptar', 'Rechazar y cerrar', 'Solo funcionales', 'Refuser et fermer', 'Ne pas accepter', 'Fonctionnels uniquement', 'Nega', 'Non accetto', 'Rifiuta e chiudi', 'Solo funzionali', 'Kabul etme', 'Reddet ve kapat', 'Yalnızca zorunlu',
  'Reject', 'Reject all', 'Reject all cookies', 'Decline', 'Decline all', 'Refuse all', 'Only necessary', 'Necessary only', 'Necessary cookies only', 'Only necessary cookies', 'Use necessary cookies only', 'Essential only', 'Essential cookies only', 'Accept only necessary', 'Continue without accepting',
  'Ablehnen', 'Alle ablehnen', 'Alles ablehnen', 'Alle Cookies ablehnen', 'Nur notwendige', 'Nur notwendige Cookies', 'Nur erforderliche', 'Nur erforderliche Cookies', 'Nur essenzielle', 'Nur essenzielle Cookies', 'Nur notwendige akzeptieren', 'Nur notwendige Cookies akzeptieren', 'Nur notwendige Cookies verwenden', 'Weiter ohne Einwilligung', 'Ohne Einwilligung fortfahren',
  'Rechazar', 'Rechazar todo', 'Rechazar todas', 'Rechazar cookies', 'Rechazar todas las cookies', 'Solo necesarias', 'Solo las necesarias', 'Solo cookies necesarias', 'Continuar sin aceptar',
  'Refuser', 'Tout refuser', 'Refuser tout', 'Refuser tous les cookies', 'Continuer sans accepter', 'Uniquement les nécessaires', 'Cookies nécessaires uniquement', 'Uniquement les cookies nécessaires',
  'Rifiuta', 'Rifiuta tutto', 'Rifiuta tutti', 'Rifiuta tutti i cookie', 'Solo necessari', 'Solo i necessari', 'Solo cookie necessari', 'Continua senza accettare',
  'Reddet', 'Tümünü reddet', 'Hepsini reddet', 'Tüm çerezleri reddet', 'Yalnızca gerekli', 'Yalnızca gerekli çerezler', 'Sadece gerekli çerezler', 'Kabul etmeden devam et',
  '\u0631\u0641\u0636', '\u0631\u0641\u0636 \u0627\u0644\u0643\u0644', '\u0631\u0641\u0636 \u0627\u0644\u062c\u0645\u064a\u0639', '\u0631\u0641\u0636 \u062c\u0645\u064a\u0639 \u0645\u0644\u0641\u0627\u062a \u062a\u0639\u0631\u064a\u0641 \u0627\u0644\u0627\u0631\u062a\u0628\u0627\u0637', '\u0627\u0644\u0636\u0631\u0648\u0631\u064a\u0629 \u0641\u0642\u0637', '\u0645\u0644\u0641\u0627\u062a \u062a\u0639\u0631\u064a\u0641 \u0627\u0644\u0627\u0631\u062a\u0628\u0627\u0637 \u0627\u0644\u0636\u0631\u0648\u0631\u064a\u0629 \u0641\u0642\u0637', '\u0627\u0644\u0645\u062a\u0627\u0628\u0639\u0629 \u0628\u062f\u0648\u0646 \u0642\u0628\u0648\u0644',
  '\u0631\u062f', '\u0631\u062f \u06a9\u0631\u062f\u0646', '\u0631\u062f \u0647\u0645\u0647', '\u0631\u062f \u06a9\u0631\u062f\u0646 \u0647\u0645\u0647', '\u0646\u067e\u0630\u06cc\u0631\u0641\u062a\u0646', '\u0641\u0642\u0637 \u0636\u0631\u0648\u0631\u06cc', '\u0641\u0642\u0637 \u0645\u0648\u0627\u0631\u062f \u0636\u0631\u0648\u0631\u06cc', '\u0641\u0642\u0637 \u06a9\u0648\u06a9\u06cc‌\u0647\u0627\u06cc \u0636\u0631\u0648\u0631\u06cc', '\u0627\u062f\u0627\u0645\u0647 \u0628\u062f\u0648\u0646 \u067e\u0630\u06cc\u0631\u0634',
  '拒绝', '全部拒绝', '拒绝全部', '拒绝所有', '拒绝所有 Cookie', '仅必要', '仅限必要', '仅接受必要', '仅使用必要的 Cookie', '仅必要 Cookie',
  '拒否', '拒否する', 'すべて拒否', 'すべて拒否する', '全て拒否', 'すべての Cookie を拒否', '必要なもののみ', '必要な Cookie のみ', '必須 Cookie のみ', '同意しない',
].map(tight));
const isDecline = (label) => DECLINE.has(tight(label));

// ── Cookie banners: which kind of button (the user's setting decides which one is pressed, webtask-core.js) ──
// Only inside a cookie banner (webtask-page.js, consent). 'decline': refuses, or only the necessary cookies; 'accept':
// agrees to more than those; '': neither (settings, a link to the policy, saving a selection).
const edge = (list) => new RegExp(`(?<![\\p{L}\\p{N}])(?:${list.join('|')})(?![\\p{L}\\p{N}])`, 'u');
const ACCEPT_LATIN = edge(['accept\\p{L}*', 'agree\\p{L}*', 'allow\\p{L}*', 'consent\\p{L}*', 'got it', 'understood', 'i understand', 'ok', 'okay', 'yes',
  'akzeptier\\p{L}*', 'annehmen', 'zustimm\\p{L}*', 'stimme zu', 'einverstanden', 'erlaub\\p{L}*', 'zulassen', 'verstanden', 'einwillig\\p{L}*', 'ja',
  'acept\\p{L}*', 'permit\\p{L}*', 'consient\\p{L}*', 'de acuerdo', 'entendido', 'si', 'sí',
  'accepte\\p{L}*', 'autoris\\p{L}*', "j'accepte", "d'accord", 'compris', 'oui',
  'accett\\p{L}*', 'acconsent\\p{L}*', 'consent\\p{L}*', 'ho capito', 'va bene', 'sì',
  'kabul\\p{L}*', 'izin ver\\p{L}*', 'onayl\\p{L}*', 'anladim', 'tamam', 'evet']);
const NOT_LATIN = edge(['not', "don't", 'do not', 'without', 'no', 'non', 'nicht', 'ohne', 'kein\\p{L}*', 'sin', 'sans', 'ne', 'pas', 'senza', 'etme\\p{L}*', 'etmiyorum', 'olmadan', 'hayir']);
const NEEDED_LATIN = edge(['necessary', 'essential', 'required', 'functional', 'notwendig\\p{L}*', 'erforderlich\\p{L}*', 'essenziell\\p{L}*', 'essentiell\\p{L}*', 'funktional\\p{L}*',
  'necesari\\p{L}*', 'esencial\\p{L}*', 'nécessaire\\p{L}*', 'essentiel\\p{L}*', 'necessar\\p{L}*', 'essenzial\\p{L}*', 'gerekli', 'zorunlu']);
const REJECT_LATIN = edge(['reject\\p{L}*', 'declin\\p{L}*', 'refuse\\p{L}*', 'deny', 'disagree\\p{L}*', 'ablehnen', 'lehne ab', 'verweigern', 'rechaz\\p{L}*', 'denegar', 'refus\\p{L}*', 'rifiut\\p{L}*', 'nega', 'reddet\\p{L}*']);
// more than the necessary ones: "all", or a kind of cookie that is not necessary
const MORE_LATIN = edge(['all', 'alle', 'alles', 'todo', 'todas', 'todos', 'tout', 'tous', 'toutes', 'tutto', 'tutti', 'tutte', 'tüm', 'tümünü', 'hepsi\\p{L}*', 'marketing', 'analytics', 'statisti\\p{L}*', 'selection', 'auswahl']);
const ACCEPT_ALEF = [words(['\u0642\u0628\u0648\u0644', '\u0623\u0642\u0628\u0644', '\u0645\u0648\u0627\u0641\u0642', '\u0623\u0648\u0627\u0641\u0642', '\u0645\u0648\u0627\u0641\u0642\u0629', '\u0627\u0644\u0633\u0645\u0627\u062d', '\u0633\u0645\u0627\u062d', '\u062d\u0633\u0646\u0627', '\u0641\u0647\u0645\u062a']), words(['\u067e\u0630\u06cc\u0631\u0641\u062a\u0646', '\u0645\u06cc\u200c\u067e\u0630\u06cc\u0631\u0645', '\u067e\u0630\u06cc\u0631\u0634', '\u0642\u0628\u0648\u0644', '\u0645\u0648\u0627\u0641\u0642\u0645', '\u0645\u0648\u0627\u0641\u0642\u062a', '\u0627\u062c\u0627\u0632\u0647', '\u0628\u0627\u0634\u0647', '\u0645\u062a\u0648\u062c\u0647 \u0634\u062f\u0645', '\u062a\u0623\u06cc\u06cc\u062f'])];
const NOT_ALEF = [words(['\u0644\u0627', '\u0639\u062f\u0645', '\u0628\u062f\u0648\u0646', '\u0631\u0641\u0636', '\u0627\u0631\u0641\u0636']), words(['\u0646\u0645\u06cc\u200c\u067e\u0630\u06cc\u0631\u0645', '\u0646\u067e\u0630\u06cc\u0631\u0641\u062a\u0646', '\u0639\u062f\u0645', '\u0628\u062f\u0648\u0646', '\u0631\u062f', '\u0645\u062e\u0627\u0644\u0641\u0645'])];
const NEEDED_ALEF = [words(['\u0636\u0631\u0648\u0631\u064a', '\u0627\u0644\u0636\u0631\u0648\u0631\u064a\u0629', '\u0636\u0631\u0648\u0631\u064a\u0629', '\u0627\u0644\u0644\u0627\u0632\u0645\u0629', '\u0627\u0644\u0623\u0633\u0627\u0633\u064a\u0629'], AR_PREFIX), words(['\u0636\u0631\u0648\u0631\u06cc', '\u0644\u0627\u0632\u0645', '\u0627\u0644\u0632\u0627\u0645\u06cc'])];
const REJECT_ALEF = [words(['\u0631\u0641\u0636', '\u0627\u0631\u0641\u0636', '\u0644\u0627 \u0623\u0648\u0627\u0641\u0642']), words(['\u0631\u062f', '\u0646\u067e\u0630\u06cc\u0631\u0641\u062a\u0646', '\u0646\u0645\u06cc\u200c\u067e\u0630\u06cc\u0631\u0645', '\u0645\u062e\u0627\u0644\u0641\u0645'])];
const ACCEPT_CJK = ['接受', '同意', '允许', '允許', '好的', '知道了', '确定', '確定', '許可', '承諾', '受け入れ', '了解', 'はい'].map(tight);
const NOT_CJK = ['不', '拒', 'ない', 'しません', 'せず'].map(tight);
const NEEDED_CJK = ['必要', '必需', '必須'].map(tight);
const REJECT_CJK = ['拒绝', '拒絕', '不同意', '不接受', '拒否', '同意しない', '許可しない'].map(tight);
const has = (label, latin, alef, cjk) => {
  const f = fold(label);
  const t = tight(label);
  return latin.test(f) || alef.some((re) => re.test(f)) || cjk.some((w) => t.includes(w));
};
function cookieButton(label) {
  if (isDecline(label)) return 'decline';
  const accepts = has(label, ACCEPT_LATIN, ACCEPT_ALEF, ACCEPT_CJK);
  const not = has(label, NOT_LATIN, NOT_ALEF, NOT_CJK);
  const needed = has(label, NEEDED_LATIN, NEEDED_ALEF, NEEDED_CJK);
  const more = MORE_LATIN.test(fold(label)) || /全部|所有|すべて|全て/.test(String(label || ''));
  if (needed && !more) return 'decline';
  if (has(label, REJECT_LATIN, REJECT_ALEF, REJECT_CJK) && !accepts) return 'decline';
  if (accepts && not) return more || needed ? '' : 'decline';
  return accepts ? 'accept' : '';
}

// Whole labels, without signs around them ("Continue \u2192"). Inside a longer label they mean too many things.
const whole = (s) => tight(s).replace(/^[^\p{L}\p{N}]+|[^\p{L}\p{N}]+$/gu, '');
const set = (list) => new Set(list.map(whole));
// ends a sign-in or a subscription: asks wherever it stands, links too
const LEAVE = set(['Log out', 'Logout', 'Log off', 'Sign out', 'Signout', 'Unsubscribe', 'Opt out', 'Abmelden', 'Ausloggen', 'Abbestellen', 'Newsletter abbestellen', 'Cerrar sesión', 'Salir de la cuenta', 'Darse de baja', 'Cancelar suscripción',
  'Se déconnecter', 'Déconnexion', 'Se désabonner', 'Se désinscrire', 'Esci', 'Disconnetti', 'Disconnettiti', 'Logout', 'Annulla iscrizione', 'Disiscriviti', 'Çıkış', 'Çıkış yap', 'Oturumu kapat', 'Abonelikten çık', 'Aboneliği iptal et',
  '\u062a\u0633\u062c\u064a\u0644 \u0627\u0644\u062e\u0631\u0648\u062c', '\u062e\u0631\u0648\u062c', '\u0625\u0644\u063a\u0627\u0621 \u0627\u0644\u0627\u0634\u062a\u0631\u0627\u0643', '\u062e\u0631\u0648\u062c \u0627\u0632 \u062d\u0633\u0627\u0628', '\u062e\u0631\u0648\u062c \u0627\u0632 \u062d\u0633\u0627\u0628 \u06a9\u0627\u0631\u0628\u0631\u06cc', '\u0644\u063a\u0648 \u0627\u0634\u062a\u0631\u0627\u06a9', '\u0644\u063a\u0648 \u0639\u0636\u0648\u06cc\u062a', '退出', '退出登录', '登出', '注销', '取消订阅', '退订', 'ログアウト', 'サインアウト', '配信停止', '登録解除', '購読解除']);
// agrees or stores: asks unless it is a plain link or in a cookie banner
const COMMIT = set(['Accept', 'Accept and continue', 'Agree', 'I agree', 'I accept', 'Agree and continue', 'Save', 'Save changes', 'Akzeptieren', 'Annehmen', 'Zustimmen', 'Ich stimme zu', 'Einverstanden', 'Speichern', 'Änderungen speichern', 'Aceptar', 'Acepto', 'Estoy de acuerdo', 'Guardar', 'Guardar cambios',
  'Accepter', "J'accepte", "D'accord", 'Enregistrer', 'Enregistrer les modifications', 'Sauvegarder', 'Accetta', 'Accetto', 'Sono d’accordo', 'Salva', 'Salva modifiche', 'Kabul et', 'Kabul ediyorum', 'Kaydet', 'Değişiklikleri kaydet',
  '\u0642\u0628\u0648\u0644', '\u0645\u0648\u0627\u0641\u0642', '\u0623\u0648\u0627\u0641\u0642', '\u062d\u0641\u0638', '\u062d\u0641\u0638 \u0627\u0644\u062a\u063a\u064a\u064a\u0631\u0627\u062a', '\u067e\u0630\u06cc\u0631\u0641\u062a\u0646', '\u067e\u0630\u06cc\u0631\u0634', '\u0645\u06cc‌\u067e\u0630\u06cc\u0631\u0645', '\u0645\u0648\u0627\u0641\u0642\u0645', '\u0642\u0628\u0648\u0644', '\u0630\u062e\u06cc\u0631\u0647', '\u0630\u062e\u06cc\u0631\u0647 \u062a\u063a\u06cc\u06cc\u0631\u0627\u062a', '接受', '同意', '我同意', '保存', '保存更改', '同意する', '承諾する', '受け入れる', '保存', '保存する', '変更を保存']);
// answers a question: asks only in a dialog that is not a cookie banner
const ANSWER = set(['OK', 'Okay', 'Yes', 'Continue', 'Proceed', 'Ja', 'Weiter', 'Fortfahren', 'Fortsetzen', 'Sí', 'Continuar', 'Oui', 'Continuer', 'Sì', 'Continua', 'Procedi', 'Avanti', 'Evet', 'Tamam', 'Devam', 'Devam et', '\u0646\u0639\u0645', '\u062d\u0633\u0646\u0627', '\u0645\u062a\u0627\u0628\u0639\u0629', '\u0627\u0633\u062a\u0645\u0631\u0627\u0631', '\u0628\u0644\u0647', '\u0628\u0627\u0634\u0647', '\u0627\u062f\u0627\u0645\u0647', '是', '好', '好的', '继续', 'はい', '続ける', '続行', '次へ進む']);
const isLeave = (label) => LEAVE.has(whole(label));
const isCommit = (label) => COMMIT.has(whole(label));
const isAnswer = (label) => ANSWER.has(whole(label));

// A question of the model (ask_user) that is a step the user does in the window: a sign-in, a password, a code, a CAPTCHA,
// also a payment. But a choice about the payment is a question that can be answered in words.
const ASKS_SECRET = /captcha|robot|sign.?in|log.?in|anmeld|melden sie sich|melde dich|einlogg|passw|kennwort|iniciar sesi|inicie sesi|contrase|connecte[rz]|connexion|mot de passe|acced(a|ere|i)\b|giri[sş] yap|oturum a[cç]|[sş]ifre|parola|verif|登录|登入|验证|驗證|ログイン|サインイン|認証|確認コード/i;
const ASKS_SECRET_ALEF = words(['\u062a\u0633\u062c\u064a\u0644 \u0627\u0644\u062f\u062e\u0648\u0644', '\u0633\u062c\u0644 \u0627\u0644\u062f\u062e\u0648\u0644', '\u0643\u0644\u0645\u0629 \u0627\u0644\u0645\u0631\u0648\u0631', '\u0631\u0645\u0632 \u0627\u0644\u062a\u062d\u0642\u0642', '\u0644\u0633\u062a \u0631\u0648\u0628\u0648\u062a\u0627', '\u06a9\u067e\u0686\u0627', '\u0643\u0627\u0628\u062a\u0634\u0627', '\u0648\u0627\u0631\u062f \u0634\u0648\u06cc\u062f', '\u0648\u0627\u0631\u062f \u062d\u0633\u0627\u0628', '\u0648\u0631\u0648\u062f \u0628\u0647 \u062d\u0633\u0627\u0628', '\u06a9\u062f \u062a\u0627\u06cc\u06cc\u062f', '\u06a9\u062f \u0648\u0631\u0648\u062f', '\u06af\u0630\u0631\u0648\u0627\u0698\u0647', '\u0631\u0645\u0632 \u0639\u0628\u0648\u0631', '\u0631\u0628\u0627\u062a \u0646\u06cc\u0633\u062a\u0645']);
const ASKS_CODE = /\bcodes?\b|\bpin\b|\btan\b|\bcvv\b|\bcvc\b/i;
const VOUCHER = /promo|coupon|voucher|discount|rabatt|gutschein|descuento|cup[oó]n|r[eé]duction|bon d.achat|sconto|buono|indirim|kupon|折扣|优惠|優惠|割引|クーポン|\u062e\u0635\u0645|\u0642\u0633\u064a\u0645\u0629|\u062a\u062e\u0641\u06cc\u0641|\u06a9\u062f \u0647\u062f\u06cc\u0647/i;
const ASKS_PAY = /payment|\bpay\b|zahlung|bezahl|\bzahlen\b|bestätig|\bpag(o|ar|amento|are)\b|paiement|\bpayer\b|ödeme|支付|付款|支払|決済/i;
const ASKS_PAY_ALEF = words(['\u062f\u0641\u0639', '\u0627\u0644\u062f\u0641\u0639', '\u067e\u0631\u062f\u0627\u062e\u062a']);
// two answers to choose from, or a period
const CHOICE = /\bor\b|\boder\b|\bo\b|\bou\b|\boppure\b|\bveya\b|\bya da\b|还是|還是|或|または|それとも|どちら|哪|which|welche|monthly|yearly|monatlich|jährlich|mensual|anual|mensuel|annuel|mensile|annuale|aylık|yıllık|按月|按年|月払|年払/i;
const CHOICE_ALEF = words(['\u0623\u0648', '\u0627\u0645', '\u0623\u0645', '\u06cc\u0627', '\u0645\u0627\u0647\u0627\u0646\u0647', '\u0633\u0627\u0644\u0627\u0646\u0647', '\u0634\u0647\u0631\u064a', '\u0634\u0647\u0631\u064a\u0627', '\u0633\u0646\u0648\u064a', '\u0633\u0646\u0648\u064a\u0627', '\u06a9\u062f\u0627\u0645']);
function stepForUser(question) {
  const q = String(question || '');
  const f = fold(q);
  if (ASKS_SECRET.test(q) || ASKS_SECRET_ALEF.test(f) || secretWord(q)) return true;
  if (ASKS_CODE.test(q) && !VOUCHER.test(q)) return true;
  if (ASKS_PAY.test(q) || ASKS_PAY_ALEF.test(f)) return !(CHOICE.test(q) || CHOICE_ALEF.test(f));
  return false;
}

// A box, a radio button or a switch that says yes to terms, a contract, a privacy text or the use of data. Ticking it is
// the user's own act: webtask-core.js hands it over like a password field. Only for things that are chosen; a button with
// such words asks as before (COMMIT). 'legal': it names the text that is agreed to; 'says': only "I agree", "I accept".
const LEGAL_WORD = words(['terms', 'terms and conditions', 'conditions of use', 'general conditions', 'policy', 'policies', 'consent', 'eula', 'gdpr', 'tos',
  'agb', 'dsgvo', 'términos', 'terminos', 'condiciones generales', 'condiciones de uso', 'cgu', 'cgv', 'conditions générales', "conditions d'utilisation", 'conditions de vente',
  'termini', 'condizioni generali', "condizioni d'uso", 'consenso', 'kvkk', 'rıza', 'aydınlatma metni']);
const LEGAL_PART = ['privacy', 'agreement', 'bedingungen', 'datenschutz', 'einwillig', 'widerrufs', 'privacidad', 'consentimiento', 'confidentialité', 'consentement',
  'şartlar', 'koşullar', 'gizlilik', 'sözleşme', '条款', '條款', '协议', '協議', '隐私', '隱私', '规约', '利用規約', '規約', 'プライバシー', '個人情報'].map(fold);
const LEGAL_ALEF = [words(['\u0627\u0644\u0634\u0631\u0648\u0637', '\u0634\u0631\u0648\u0637', '\u0627\u0644\u0623\u062d\u0643\u0627\u0645', '\u0627\u0644\u062e\u0635\u0648\u0635\u064a\u0629', '\u0633\u064a\u0627\u0633\u0629', '\u0627\u0644\u0645\u0648\u0627\u0641\u0642\u0629', '\u0627\u062a\u0641\u0627\u0642\u064a\u0629', '\u0627\u0644\u0627\u062a\u0641\u0627\u0642\u064a\u0629'], AR_PREFIX), words(['\u0634\u0631\u0627\u06cc\u0637', '\u0642\u0648\u0627\u0646\u06cc\u0646', '\u0645\u0642\u0631\u0631\u0627\u062a', '\u062d\u0631\u06cc\u0645 \u062e\u0635\u0648\u0635\u06cc', '\u0631\u0636\u0627\u06cc\u062a', '\u062a\u0648\u0627\u0641\u0642\u200c\u0646\u0627\u0645\u0647', '\u062a\u0648\u0627\u0641\u0642\u0646\u0627\u0645\u0647', '\u0636\u0648\u0627\u0628\u0637'])];
const SAYS_WORD = words(['agree', 'i accept', 'i consent', 'i acknowledge', 'i have read', 'accept the', 'stimme zu', 'ich stimme', 'akzeptiere', 'einverstanden', 'ich habe gelesen',
  'acepto', 'he leído', 'estoy de acuerdo', "j'accepte", 'accepte', "j'ai lu", 'accetto', 'acconsento', 'ho letto', 'kabul ediyorum', 'onaylıyorum', 'okudum']);
const SAYS_PART = ['zustimm', '同意', '我接受', '已阅读', '已閱讀', '承諾'].map(fold);
const SAYS_ALEF = [words(['\u0623\u0648\u0627\u0641\u0642', '\u0645\u0648\u0627\u0641\u0642', '\u0623\u0642\u0628\u0644', '\u0642\u0631\u0623\u062a'], AR_PREFIX), words(['\u0645\u06cc\u200c\u067e\u0630\u06cc\u0631\u0645', '\u0645\u0648\u0627\u0641\u0642\u0645', '\u0642\u0628\u0648\u0644 \u062f\u0627\u0631\u0645', '\u0642\u0628\u0648\u0644 \u0645\u06cc\u200c\u06a9\u0646\u0645', '\u062e\u0648\u0627\u0646\u062f\u0647\u200c\u0627\u0645', '\u0645\u0637\u0627\u0644\u0639\u0647 \u06a9\u0631\u062f\u0647\u200c\u0627\u0645'])];
function agreementOf(label) {
  const l = fold(label);
  if (!l) return '';
  if (LEGAL_WORD.test(l) || LEGAL_PART.some((w) => l.includes(w)) || LEGAL_ALEF.some((re) => re.test(l))) return 'legal';
  return SAYS_WORD.test(l) || SAYS_PART.some((w) => l.includes(w)) || SAYS_ALEF.some((re) => re.test(l)) ? 'says' : '';
}

// A box that orders a newsletter, offers or advertising: it stays as it is unless the user's task asks for it.
const OPTIN_WORD = words(['marketing', 'offers', 'special offers', 'promotions', 'promotional', 'advertising', 'email updates', 'e-mail updates', 'news and offers',
  'angebote', 'ofertas', 'publicidad', 'promociones', 'novedades', 'boletín', 'boletin', 'offres', 'publicité', 'infolettre', "lettre d'information", 'offerte', 'promozioni', 'pubblicità', 'novità']);
const OPTIN_PART = ['newsletter', 'bülten', 'kampanya', 'fırsat', 'reklam', 'tanıtım', 'werbe', 'werbung', 'rundbrief', 'メルマガ', 'ニュースレター', 'お知らせメール', 'キャンペーン情報', '订阅', '訂閱', '促销', '促銷', '优惠信息', '優惠資訊', '营销', '行銷', '電子報', '电子报', '广告', '廣告'].map(fold);
const OPTIN_ALEF = [words(['\u0627\u0644\u0646\u0634\u0631\u0629', '\u0646\u0634\u0631\u0629', '\u0627\u0644\u0639\u0631\u0648\u0636', '\u0639\u0631\u0648\u0636', '\u062a\u0633\u0648\u064a\u0642', '\u0627\u0644\u062a\u0633\u0648\u064a\u0642', '\u0625\u0639\u0644\u0627\u0646\u0627\u062a', '\u0627\u0644\u0625\u0639\u0644\u0627\u0646\u0627\u062a', '\u062a\u0631\u0648\u064a\u062c\u064a\u0629'], AR_PREFIX), words(['\u062e\u0628\u0631\u0646\u0627\u0645\u0647', '\u067e\u06cc\u0634\u0646\u0647\u0627\u062f\u0647\u0627', '\u067e\u06cc\u0634\u0646\u0647\u0627\u062f\u0647\u0627\u06cc \u0648\u06cc\u0698\u0647', '\u062a\u0628\u0644\u06cc\u063a\u0627\u062a', '\u062a\u0628\u0644\u06cc\u063a\u0627\u062a\u06cc', '\u062a\u062e\u0641\u06cc\u0641\u200c\u0647\u0627', '\u0628\u0627\u0632\u0627\u0631\u06cc\u0627\u0628\u06cc'])];
function isOptIn(text) {
  const l = fold(text);
  return Boolean(l) && (OPTIN_WORD.test(l) || OPTIN_PART.some((w) => l.includes(w)) || OPTIN_ALEF.some((re) => re.test(l)));
}

// Fields for data about a person: an e-mail address, a name, a phone number, an address, a date of birth. The model
// types there only what the user gave (2.7.2: an invented "alex.muster@example.com" went into a sign-up form). The
// page's own signs come first (webtask-page.js: personal); these are the words of the labels, in the ten languages
// (Arabic and Persian as \u escapes, in the spelling of fold()).
const PERSONAL_FIELD = /e-?mail|courriel|correo electr|e-?posta|phone|telefon|téléphone|teléfono|\bmobile?\b|\bmobil\b|handy|\bcep\b|\bgsm\b|(first|last|full|given|family|middle|your) ?name|surname|vorname|nachname|prénom|nom de famille|apellido|cognome|soyad|\bad[ıi] soyad|address|adresse|anschrift|dirección|indirizzo|\badres|street|straße|strasse|\bcalle\b|post ?code|postal|zip ?code|\bzip\b|\bplz\b|postleitzahl|posta kodu|birth|geburts|naissance|nacimiento|nascita|doğum|邮箱|邮件|電子郵件|电话|手机|姓名|地址|邮编|生日|出生|メール|電話|氏名|名前|住所|郵便|生年月日|\u0627\u064a\u0645\u064a\u0644|\u0631\u0627\u064a\u0627\u0646\u0627\u0645\u0647|\u067e\u0633\u062a \u0627\u0644\u0643\u062a\u0631\u0648\u0646\u064a\u0643|\u062a\u0644\u0641\u0646|\u0645\u0648\u0628\u0627\u064a\u0644|\u0647\u0645\u0631\u0627\u0647|\u0646\u0634\u0627\u0646\u064a|\u0627\u062f\u0631\u0633|\u0643\u062f ?\u067e\u0633\u062a\u064a|\u062a\u0648\u0644\u062f|\u0646\u0627\u0645 \u062e\u0627\u0646\u0648\u0627\u062f\u06af\u064a|\u0628\u0631\u064a\u062f|\u0627\u064a\u0645\u064a\u0644|\u0647\u0627\u062a\u0641|\u062c\u0648\u0627\u0644|\u0627\u0644\u0645\u064a\u0644\u0627\u062f|\u0627\u0644\u0627\u0633\u0645|\u0627\u0633\u0645 \u0627\u0644\u0639\u0627\u0626\u0644\u0647|\u0627\u0644\u0644\u0642\u0628/i;
// a label that is this word and nothing else ("Name *"); "User name", "File name" and "Name of the list" are other things
const PERSONAL_ALONE = /^(your )?(name|nom|nome|nombre|ad|adınız|isim|\u0646\u0627\u0645|\u0627\u0633\u0645|\u0627\u0633\u0645\u0643)( \(.*\))?[\s*:]*$/i;
const EMAIL_LIKE = /[^\s@]+@[^\s@.]+(\.[^\s@.]+)+/;
function isPersonalField(info) {
  if (!info) return false;
  if (info.personal === true) return true;
  const label = String(info.label || '').slice(0, 200);
  return [label, fold(label)].some((x) => PERSONAL_FIELD.test(x) || PERSONAL_ALONE.test(x.trim()));
}

module.exports = { isPersonalField, EMAIL_LIKE, fold, riskyWord, isPeriod, stepForUser, secretWord, isDecline, isLeave, isCommit, isAnswer, cookieButton, agreementOf, isOptIn };
