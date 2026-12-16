"""Create tests/test.fodt (8 paragraphs incl. 2 headings, "Apfel" 3x, one tracked deletion).

Needs soffice listening on port 2002:
  soffice --headless --norestore --accept="socket,host=localhost,port=2002;urp;"
"""
import os, uno
from com.sun.star.beans import PropertyValue
def pv(n,v): p=PropertyValue(); p.Name=n; p.Value=v; return p
r=uno.getComponentContext().ServiceManager.createInstanceWithContext('com.sun.star.bridge.UnoUrlResolver',uno.getComponentContext())
ctx=r.resolve('uno:socket,host=localhost,port=2002;urp;StarOffice.ComponentContext')
d=ctx.ServiceManager.createInstanceWithContext('com.sun.star.frame.Desktop',ctx)
doc=d.loadComponentFromURL('private:factory/swriter','_blank',0,())
t=doc.Text; c=t.createTextCursor()
paras=[("Heading 1","Einleitung"),("Standard","Der Apfel ist rot."),("Standard","Zweiter Absatz ohne das Wort."),
 ("Standard","Hier steht noch ein Apfel."),("Heading 2","Details"),("Standard","Ein dritter Apfel liegt hier."),
 ("Standard","Fünfter Absatz mit Löschung."),("Standard","Letzter Absatz.")]
for i,(st,tx) in enumerate(paras):
    if i: t.insertControlCharacter(c,0,False)  # PARAGRAPH_BREAK
    c.ParaStyleName=st; t.insertString(c,tx,False)
# tracked change: delete word "Löschung" in paragraph 7 (contains no 'Apfel'), and a tracked deletion of "Apfel" elsewhere? keep one change
doc.RecordChanges=True
sd=doc.createSearchDescriptor(); sd.SearchString="mit Löschung"; f=doc.findFirst(sd); f.setString("")
doc.RecordChanges=False
doc.storeToURL(uno.systemPathToFileUrl(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'test.fodt')),(pv('FilterName','OpenDocument Text Flat XML'),))
print(repr(t.getString())); print("redlines",doc.Redlines.Count)
doc.close(True)
