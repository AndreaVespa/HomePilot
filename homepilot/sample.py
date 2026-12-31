"""Clearly labelled synthetic data, contains no user's phone data."""
def icon(name,ident):
    return {"displayName":name,"displayIdentifier":ident,"bundleIdentifier":ident}
DEMO=[
 [icon("Phone","com.apple.mobilephone"), icon("Safari","com.apple.mobilesafari")],
 [icon("WhatsApp","net.whatsapp.WhatsApp"),icon("REPVARA","demo.repvara"),icon("Amazon","demo.amazon"),
  icon("Teams","demo.teams"),icon("Revolut","demo.revolut"),icon("Instagram","demo.instagram"),
  {"listType":"widget","displayName":"Weather","userSelectedElementIdentifier":"example-widget"},
  {"listType":"folder","displayName":"Misc","iconLists":[[icon("Spotify","demo.spotify"),icon("Trenitalia","demo.trenitalia"),icon("ChatGPT","demo.chatgpt")]]}],
 [icon("Netflix","demo.netflix"),icon("Calculator","com.apple.calculator"),icon("Strava","demo.strava"),
  icon("PayPal","demo.paypal"),icon("Booking","demo.booking")]]
