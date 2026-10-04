"""
Remote-friendly companies outside the Fortune 500 - mostly software, internet and
consumer brands that regularly hire remote Growth, Lifecycle, Email, Field and
Demand Gen marketers.

Format: Company|website domain
The bot finds each company's own job page automatically (just like the Fortune 500).
To add a company, add a line. To drop one, delete its line.
These get "ranks" from 1001 up so they sort after the Fortune 500 in the spreadsheet.
"""

REMOTE_RAW = """
HubSpot|hubspot.com
Twilio|twilio.com
GitLab|gitlab.com
Zapier|zapier.com
Webflow|webflow.com
Dropbox|dropbox.com
Atlassian|atlassian.com
Asana|asana.com
Okta|okta.com
Datadog|datadoghq.com
Cloudflare|cloudflare.com
CrowdStrike|crowdstrike.com
Zscaler|zscaler.com
Snowflake|snowflake.com
Databricks|databricks.com
MongoDB|mongodb.com
Elastic|elastic.co
DocuSign|docusign.com
Box|box.com
Zendesk|zendesk.com
Zoom|zoom.com
Shopify|shopify.com
Squarespace|squarespace.com
GoDaddy|godaddy.com
Wix|wix.com
Automattic|automattic.com
Klaviyo|klaviyo.com
Braze|braze.com
Iterable|iterable.com
Customer.io|customer.io
Attentive|attentive.com
Sprout Social|sproutsocial.com
Hootsuite|hootsuite.com
Sprinklr|sprinklr.com
Qualtrics|qualtrics.com
Medallia|medallia.com
Gong|gong.io
Outreach|outreach.io
Salesloft|salesloft.com
ZoomInfo|zoominfo.com
6sense|6sense.com
Demandbase|demandbase.com
Gainsight|gainsight.com
Highspot|highspot.com
Seismic|seismic.com
Calendly|calendly.com
Miro|miro.com
Notion|notion.so
Airtable|airtable.com
Figma|figma.com
Canva|canva.com
Grammarly|grammarly.com
Duolingo|duolingo.com
Coursera|coursera.org
Udemy|udemy.com
Chegg|chegg.com
Instacart|instacart.com
Pinterest|pinterest.com
Reddit|reddit.com
Snap|snap.com
Spotify|spotify.com
Roku|roku.com
Peloton|onepeloton.com
Yelp|yelp.com
Zillow|zillow.com
Redfin|redfin.com
Opendoor|opendoor.com
Compass|compass.com
Etsy|etsy.com
Lyft|lyft.com
Robinhood|robinhood.com
Coinbase|coinbase.com
Stripe|stripe.com
Plaid|plaid.com
Chime|chime.com
SoFi|sofi.com
Affirm|affirm.com
Brex|brex.com
Ramp|ramp.com
Mercury|mercury.com
Gusto|gusto.com
Rippling|rippling.com
Deel|deel.com
Remote|remote.com
Justworks|justworks.com
Paycor|paycor.com
Paylocity|paylocity.com
Toast|toasttab.com
Marqeta|marqeta.com
BILL|bill.com
Navan|navan.com
Expensify|expensify.com
Carta|carta.com
Pipedrive|pipedrive.com
Freshworks|freshworks.com
monday.com|monday.com
Smartsheet|smartsheet.com
ClickUp|clickup.com
Wrike|wrike.com
Procore|procore.com
Samsara|samsara.com
Motive|gomotive.com
Olo|olo.com
Thumbtack|thumbtack.com
Angi|angi.com
Nextdoor|nextdoor.com
Bumble|bumble.com
Match Group|mtch.com
Hinge Health|hingehealth.com
Omada Health|omadahealth.com
Teladoc Health|teladochealth.com
Hims & Hers|hims.com
Ro|ro.co
Noom|noom.com
Calm|calm.com
Headspace|headspace.com
Talkspace|talkspace.com
Lyra Health|lyrahealth.com
Spring Health|springhealth.com
Modern Health|modernhealth.com
Included Health|includedhealth.com
Zocdoc|zocdoc.com
GoodRx|goodrx.com
Clover Health|cloverhealth.com
Devoted Health|devoted.com
Babylist|babylist.com
Thrive Market|thrivemarket.com
Warby Parker|warbyparker.com
Allbirds|allbirds.com
Glossier|glossier.com
Rent the Runway|renttherunway.com
Stitch Fix|stitchfix.com
ThredUp|thredup.com
Faire|faire.com
Fanatics|fanatics.com
StubHub|stubhub.com
Eventbrite|eventbrite.com
Vimeo|vimeo.com
Wistia|wistia.com
Mozilla|mozilla.org
DuckDuckGo|duckduckgo.com
1Password|1password.com
Dashlane|dashlane.com
Proofpoint|proofpoint.com
Rapid7|rapid7.com
Tenable|tenable.com
SentinelOne|sentinelone.com
KnowBe4|knowbe4.com
Arctic Wolf|arcticwolf.com
Snyk|snyk.io
HashiCorp|hashicorp.com
Confluent|confluent.io
PagerDuty|pagerduty.com
New Relic|newrelic.com
Dynatrace|dynatrace.com
Sumo Logic|sumologic.com
Fivetran|fivetran.com
dbt Labs|getdbt.com
Amplitude|amplitude.com
Mixpanel|mixpanel.com
Optimizely|optimizely.com
Contentful|contentful.com
Sitecore|sitecore.com
Acquia|acquia.com
Semrush|semrush.com
Similarweb|similarweb.com
Yext|yext.com
Later|later.com
Buffer|buffer.com
Typeform|typeform.com
SurveyMonkey|surveymonkey.com
Jotform|jotform.com
Dialpad|dialpad.com
RingCentral|ringcentral.com
Aircall|aircall.io
Five9|five9.com
Talkdesk|talkdesk.com
Genesys|genesys.com
UserTesting|usertesting.com
G2|g2.com
Clari|clari.com
Chili Piper|chilipiper.com
Apollo.io|apollo.io
Jasper|jasper.ai
Writer|writer.com
OpenAI|openai.com
Anthropic|anthropic.com
Scale AI|scale.com
Glean|glean.com
Intercom|intercom.com
Front|front.com
Help Scout|helpscout.com
Sendoso|sendoso.com
Vidyard|vidyard.com
ON24|on24.com
Cvent|cvent.com
Bizzabo|bizzabo.com
TechTarget|techtarget.com
Gartner|gartner.com
Forrester|forrester.com
Conductor|conductor.com
BrightEdge|brightedge.com
Grafana Labs|grafana.com
Vercel|vercel.com
Netlify|netlify.com
Supabase|supabase.com
PostHog|posthog.com
Sentry|sentry.io
Postman|postman.com
JFrog|jfrog.com
Docker|docker.com
CircleCI|circleci.com
LaunchDarkly|launchdarkly.com
Retool|retool.com
Linear|linear.app
Toggl|toggl.com
Hotjar|hotjar.com
Close|close.com
Hubstaff|hubstaff.com
Lattice|lattice.com
Culture Amp|cultureamp.com
15Five|15five.com
Greenhouse|greenhouse.com
Ashby|ashbyhq.com
Workato|workato.com
Celonis|celonis.com
UiPath|uipath.com
Alteryx|alteryx.com
Domo|domo.com
ThoughtSpot|thoughtspot.com
Sigma Computing|sigmacomputing.com
Pendo|pendo.io
WalkMe|walkme.com
Appcues|appcues.com
FullStory|fullstory.com
Quantum Metric|quantummetric.com
Contentsquare|contentsquare.com
Bazaarvoice|bazaarvoice.com
Yotpo|yotpo.com
Gorgias|gorgias.com
Recharge|rechargepayments.com
BigCommerce|bigcommerce.com
Grubhub|grubhub.com
Gopuff|gopuff.com
Rover|rover.com
Care.com|care.com
Upwork|upwork.com
Fiverr|fiverr.com
Toptal|toptal.com
Indeed|indeed.com
LinkedIn|linkedin.com
Glassdoor|glassdoor.com
ZipRecruiter|ziprecruiter.com
Lemonade|lemonade.com
Root Insurance|joinroot.com
Hippo|hippo.com
NerdWallet|nerdwallet.com
LendingClub|lendingclub.com
Upstart|upstart.com
Betterment|betterment.com
Wealthfront|wealthfront.com
Acorns|acorns.com
Varo Bank|varomoney.com
Dave|dave.com
MoneyLion|moneylion.com
"""


def load_remote_companies(start_rank=1001):
    out = []
    for i, line in enumerate(l for l in REMOTE_RAW.strip().splitlines() if l.strip()):
        name, domain = line.split("|")
        out.append({"rank": start_rank + i, "name": name.strip(), "domain": domain.strip(),
                    "list": "Remote-friendly"})
    return out
