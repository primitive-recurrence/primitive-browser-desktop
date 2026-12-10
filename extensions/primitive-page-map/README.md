# Primitive Page Map

Open the extension on a web page or use Alt+Shift+Y. The popup reads the current document once and shows its rendered headings and ordinary web links. Choose a numbered link to open it in the same tab, or copy the JSON into an offline index. The extension requests `activeTab` and `scripting`. It stores no history and makes no network requests.

For Firefox or Zen, use **This Firefox → Load Temporary Add-on** in `about:debugging` and select `manifest.json`. In Chromium, use **Load unpacked** in the extensions manager and choose this directory. Apple's Safari Web Extension Packager provides the Safari packaging path. [Safari packaging](https://developer.apple.com/documentation/safariservices/packaging-a-web-extension-for-safari)

The schema is `primitive.page-map/1`. Each heading holds its level and label. Each link holds its label and full resolved URL. Its array index is valid for this observation only. Fragments and queries are significant. The URL remains the lookup key across observations. The extractor visits up to 4,096 elements in the top document and returns up to 32 headings and 128 distinct links. `partial` reports a scan or count limit. Form fields, frames and shadow roots are outside this observation. `deviceAPIs` lists interfaces exposed by the browser in this context. Device selection and grants belong to the host browser.

A stored page map contains page titles, URLs and link text from the selected page.
