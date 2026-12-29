/**
 * DAM Masjid — Backend Google Sheets (satu sel JSON di sheet "DB")
 * ------------------------------------------------------------------
 * 1) Buat Google Spreadsheet baru, buka Extensions > Apps Script,
 *    hapus isi Code.gs, tempel file ini, lalu Save.
 * 2) Jalankan fungsi setupDAM sekali (izinkan akses spreadsheet).
 * 3) Deploy > New deployment > Web app.
 *    Execute as: Me | Who has access: Anyone. Lalu Deploy dan salin
 *    URL Web App ke panel admin aplikasi (tab Google Sheets).
 * ------------------------------------------------------------------
 */
var SHEET_DB_ = "DB";
var CELL_ = "A2";

function setupDAM() {
  var ss = SpreadsheetApp.getActiveSpreadsheet();
  var sh = ss.getSheetByName(SHEET_DB_);
  if (!sh) sh = ss.insertSheet(SHEET_DB_);
  sh.getRange("A1").setValue("JSON data aplikasi DAM Masjid (jangan edit manual)");
  if (!sh.getRange(CELL_).getValue()) sh.getRange(CELL_).setValue("{}");
}

function _sh_() {
  var ss = SpreadsheetApp.getActiveSpreadsheet();
  var sh = ss.getSheetByName(SHEET_DB_);
  if (!sh) {
    sh = ss.insertSheet(SHEET_DB_);
    sh.getRange("A1").setValue("JSON data aplikasi DAM Masjid (jangan edit manual)");
    sh.getRange(CELL_).setValue("{}");
  }
  return sh;
}

function _out_(obj) {
  return ContentService
    .createTextOutput(JSON.stringify(obj))
    .setMimeType(ContentService.MimeType.JSON);
}

function doGet(e) {
  try {
    var action = (e && e.parameter && e.parameter.action) || "load";
    if (action === "ping") return _out_({ ok: true, app: "DAM Masjid" });
    var raw = _sh_().getRange(CELL_).getValue() || "{}";
    return _out_(JSON.parse(raw));
  } catch (err) {
    return _out_({ ok: false, error: String(err) });
  }
}

function doPost(e) {
  try {
    var body = JSON.parse(e.postData.contents);
    if (!body || body.action !== "save" || !body.data) {
      return _out_({ ok: false, error: "payload tidak valid" });
    }
    _sh_().getRange(CELL_).setValue(JSON.stringify(body.data));
    SpreadsheetApp.flush();
    return _out_({ ok: true, savedAt: new Date().toISOString() });
  } catch (err) {
    return _out_({ ok: false, error: String(err) });
  }
}
