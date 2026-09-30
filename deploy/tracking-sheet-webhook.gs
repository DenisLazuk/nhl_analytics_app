/**

 * TRK-1: Web App для приёма JSON { "values": [[...], ...] } и записи в лист.

 *

 * Deploy: таблица → Extensions → Apps Script → вставить этот код (без строк .env!)

 * → Deploy → New deployment → Web app

 *   Execute as: Me

 *   Who has access: Anyone

 * Скопировать URL вида https://script.google.com/macros/s/…/exec

 * (НЕ ссылку на docs.google.com/spreadsheets/… — она в .env не работает.)

 *

 * В .env на VPS: GOOGLE_SHEETS_WEBHOOK_URL=<exec URL>

 */

function doPost(e) {

  const payload = JSON.parse(e.postData.contents);

  const values = payload.values;

  if (!values || !values.length) {

    return ContentService.createTextOutput("empty");

  }

  const ss = SpreadsheetApp.openById("1M31sb4BrVShDnP8vDQ5Uu8XVO5QlsAJz_UFvcX7i_oc");

  // Пишем в первый лист книги. Если данные на другой вкладке — замени на getSheetByName("…").

  const sheet = ss.getSheets()[0];

  sheet.clearContents();

  sheet.getRange(1, 1, values.length, values[0].length).setValues(values);

  return ContentService.createTextOutput("ok");

}