"""
LibreOffice MCP Extension - UNO Bridge Module

This module provides a bridge between MCP operations and LibreOffice UNO API,
enabling direct manipulation of LibreOffice documents.
"""

import uno
import unohelper
from com.sun.star.beans import PropertyValue
from typing import Any, Optional, Dict, List
import logging
import traceback

# Optional imports - these may not be available in all configurations
try:
    from com.sun.star.text import XTextDocument
except ImportError:
    XTextDocument = None

try:
    from com.sun.star.sheet import XSpreadsheetDocument
except ImportError:
    XSpreadsheetDocument = None

try:
    from com.sun.star.presentation import XPresentationDocument
except ImportError:
    XPresentationDocument = None

try:
    from com.sun.star.document import XDocumentEventListener
except ImportError:
    XDocumentEventListener = None

try:
    from com.sun.star.awt import XActionListener
except ImportError:
    XActionListener = None

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def _is_instance(obj, cls):
    """Safe isinstance check that handles None class types"""
    if cls is None:
        return False
    return isinstance(obj, cls)


class UNOBridge:
    """Bridge between MCP operations and LibreOffice UNO API"""
    
    def __init__(self):
        """Initialize the UNO bridge"""
        try:
            self.ctx = uno.getComponentContext()
            self.smgr = self.ctx.ServiceManager
            self.desktop = self.smgr.createInstanceWithContext(
                "com.sun.star.frame.Desktop", self.ctx)
            logger.info("UNO Bridge initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize UNO Bridge: {e}")
            raise
    
    def create_document(self, doc_type: str = "writer") -> Any:
        """
        Create new document using UNO API
        
        Args:
            doc_type: Type of document ('writer', 'calc', 'impress', 'draw')
            
        Returns:
            Document object
        """
        try:
            url_map = {
                "writer": "private:factory/swriter",
                "calc": "private:factory/scalc", 
                "impress": "private:factory/simpress",
                "draw": "private:factory/sdraw"
            }
            
            url = url_map.get(doc_type, "private:factory/swriter")
            doc = self.desktop.loadComponentFromURL(url, "_blank", 0, ())
            logger.info(f"Created new {doc_type} document")
            return doc
            
        except Exception as e:
            logger.error(f"Failed to create document: {e}")
            raise
    
    def get_active_document(self) -> Optional[Any]:
        """Get currently active document"""
        try:
            doc = self.desktop.getCurrentComponent()
            if doc:
                logger.info("Retrieved active document")
            return doc
        except Exception as e:
            logger.error(f"Failed to get active document: {e}")
            return None
    
    def get_document_info(self, doc: Any = None) -> Dict[str, Any]:
        """Get information about a document"""
        try:
            if doc is None:
                doc = self.get_active_document()
            
            if not doc:
                return {"error": "No document available"}
            
            info = {
                "title": getattr(doc, 'Title', 'Unknown') if hasattr(doc, 'Title') else "Unknown",
                "url": doc.getURL() if hasattr(doc, 'getURL') else "",
                "modified": doc.isModified() if hasattr(doc, 'isModified') else False,
                "type": self._get_document_type(doc),
                "has_selection": self._has_selection(doc)
            }
            
            # Add document-specific information
            if _is_instance(doc, XTextDocument):
                text = doc.getText()
                info["word_count"] = len(text.getString().split())
                info["character_count"] = len(text.getString())
            elif _is_instance(doc, XSpreadsheetDocument):
                sheets = doc.getSheets()
                info["sheet_count"] = sheets.getCount()
                info["sheet_names"] = [sheets.getByIndex(i).getName() 
                                     for i in range(sheets.getCount())]
            
            return info
            
        except Exception as e:
            logger.error(f"Failed to get document info: {e}")
            return {"error": str(e)}
    
    def insert_text(self, text: str, position: Optional[int] = None, doc: Any = None) -> Dict[str, Any]:
        """
        Insert text into a document
        
        Args:
            text: Text to insert
            position: Position to insert at (None for current cursor position)
            doc: Document to insert into (None for active document)
            
        Returns:
            Result dictionary
        """
        try:
            if doc is None:
                doc = self.get_active_document()
            
            if not doc:
                return {"success": False, "error": "No active document"}

            # Check if it's a Writer document
            is_writer = _is_instance(doc, XTextDocument) or \
                        (hasattr(doc, 'supportsService') and doc.supportsService("com.sun.star.text.TextDocument")) or \
                        hasattr(doc, 'getText')

            # Handle Writer documents
            if is_writer:
                text_obj = doc.getText()

                if position is None:
                    # Insert at current cursor position
                    cursor = doc.getCurrentController().getViewCursor()
                else:
                    # Insert at specific position
                    cursor = text_obj.createTextCursor()
                    cursor.gotoStart(False)
                    cursor.goRight(position, False)

                text_obj.insertString(cursor, text, False)
                logger.info(f"Inserted {len(text)} characters into Writer document")
                return {"success": True, "message": f"Inserted {len(text)} characters"}

            # Handle other document types
            else:
                return {"success": False, "error": f"Text insertion not supported for {self._get_document_type(doc)}"}
                
        except Exception as e:
            logger.error(f"Failed to insert text: {e}")
            return {"success": False, "error": str(e)}
    
    def format_text(self, formatting: Dict[str, Any], doc: Any = None) -> Dict[str, Any]:
        """
        Apply formatting to selected text
        
        Args:
            formatting: Dictionary of formatting options
            doc: Document to format (None for active document)
            
        Returns:
            Result dictionary
        """
        try:
            if doc is None:
                doc = self.get_active_document()
            
            if not doc or self._get_document_type(doc) != "writer":
                return {"success": False, "error": "No Writer document available"}
            
            # Get current selection
            selection = doc.getCurrentController().getSelection()
            if selection.getCount() == 0:
                return {"success": False, "error": "No text selected"}
            
            # Apply formatting to selection
            text_range = selection.getByIndex(0)
            
            # Apply various formatting options
            if "bold" in formatting:
                text_range.CharWeight = 150.0 if formatting["bold"] else 100.0
            
            if "italic" in formatting:
                text_range.CharPosture = uno.Enum("com.sun.star.awt.FontSlant",
                                                  "ITALIC" if formatting["italic"] else "NONE")
            
            if "underline" in formatting:
                text_range.CharUnderline = 1 if formatting["underline"] else 0
            
            if "font_size" in formatting:
                text_range.CharHeight = formatting["font_size"]
            
            if "font_name" in formatting:
                text_range.CharFontName = formatting["font_name"]
            
            logger.info("Applied formatting to selected text")
            return {"success": True, "message": "Formatting applied successfully"}
            
        except Exception as e:
            logger.error(f"Failed to format text: {e}")
            return {"success": False, "error": str(e)}
    
    def save_document(self, doc: Any = None, file_path: Optional[str] = None) -> Dict[str, Any]:
        """
        Save a document
        
        Args:
            doc: Document to save (None for active document)
            file_path: Path to save to (None to save to current location)
            
        Returns:
            Result dictionary
        """
        try:
            if doc is None:
                doc = self.get_active_document()
            
            if not doc:
                return {"success": False, "error": "No document to save"}
            
            if file_path:
                # Save as new file
                url = uno.systemPathToFileUrl(file_path)
                doc.storeAsURL(url, ())
                logger.info(f"Saved document to {file_path}")
                return {"success": True, "message": f"Document saved to {file_path}"}
            else:
                # Save to current location
                if doc.hasLocation():
                    doc.store()
                    logger.info("Saved document to current location")
                    return {"success": True, "message": "Document saved"}
                else:
                    return {"success": False, "error": "Document has no location, specify file_path"}
                    
        except Exception as e:
            logger.error(f"Failed to save document: {e}")
            return {"success": False, "error": str(e)}
    
    def export_document(self, export_format: str, file_path: str, doc: Any = None) -> Dict[str, Any]:
        """
        Export document to different format
        
        Args:
            export_format: Target format ('pdf', 'docx', 'odt', 'txt', etc.)
            file_path: Path to export to
            doc: Document to export (None for active document)
            
        Returns:
            Result dictionary
        """
        try:
            if doc is None:
                doc = self.get_active_document()
            
            if not doc:
                return {"success": False, "error": "No document to export"}
            
            # Filter map for different formats
            filter_map = {
                'pdf': 'writer_pdf_Export',
                'docx': 'MS Word 2007 XML',
                'doc': 'MS Word 97',
                'odt': 'writer8',
                'txt': 'Text',
                'rtf': 'Rich Text Format',
                'html': 'HTML (StarWriter)'
            }
            
            filter_name = filter_map.get(export_format.lower())
            if not filter_name:
                return {"success": False, "error": f"Unsupported export format: {export_format}"}
            
            # Prepare export properties
            properties = (
                PropertyValue("FilterName", 0, filter_name, 0),
                PropertyValue("Overwrite", 0, True, 0),
            )
            
            # Export document
            url = uno.systemPathToFileUrl(file_path)
            doc.storeToURL(url, properties)
            
            logger.info(f"Exported document to {file_path} as {export_format}")
            return {"success": True, "message": f"Document exported to {file_path}"}
            
        except Exception as e:
            logger.error(f"Failed to export document: {e}")
            return {"success": False, "error": str(e)}
    
    def get_text_content(self, doc: Any = None) -> Dict[str, Any]:
        """Get text content from a document"""
        try:
            if doc is None:
                doc = self.get_active_document()

            if not doc:
                return {"success": False, "error": "No document available"}

            # Check if it's a Writer document
            is_writer = _is_instance(doc, XTextDocument) or \
                        (hasattr(doc, 'supportsService') and doc.supportsService("com.sun.star.text.TextDocument")) or \
                        hasattr(doc, 'getText')

            if is_writer:
                text = doc.getText().getString()
                return {"success": True, "content": text, "length": len(text)}
            else:
                return {"success": False, "error": f"Text extraction not supported for {self._get_document_type(doc)}"}
                
        except Exception as e:
            logger.error(f"Failed to get text content: {e}")
            return {"success": False, "error": str(e)}
    
    def get_comments(self, doc: Any = None) -> Dict[str, Any]:
        """Get all comments/annotations from the document"""
        try:
            if doc is None:
                doc = self.get_active_document()

            if not doc:
                return {"success": False, "error": "No document available"}

            comments = []

            # Try to get text fields enumeration (comments are stored as text fields)
            if hasattr(doc, 'getTextFields'):
                text_fields = doc.getTextFields()
                enum = text_fields.createEnumeration()

                while enum.hasMoreElements():
                    field = enum.nextElement()
                    # Check if it's an annotation (comment)
                    if hasattr(field, 'supportsService') and field.supportsService("com.sun.star.text.TextField.Annotation"):
                        comment_data = {
                            "author": field.Author if hasattr(field, 'Author') else "",
                            "content": field.Content if hasattr(field, 'Content') else "",
                            "date": str(field.Date) if hasattr(field, 'Date') else "",
                        }
                        # Try to get the anchor text (what the comment is attached to)
                        if hasattr(field, 'getAnchor'):
                            anchor = field.getAnchor()
                            if hasattr(anchor, 'getString'):
                                comment_data["anchor_text"] = anchor.getString()[:100]  # First 100 chars
                        comments.append(comment_data)

            return {"success": True, "comments": comments, "count": len(comments)}

        except Exception as e:
            logger.error(f"Failed to get comments: {e}")
            return {"success": False, "error": str(e)}

    def add_comment(self, text: str, author: str = "Claude", doc: Any = None) -> Dict[str, Any]:
        """Add a comment at the current cursor position"""
        try:
            if doc is None:
                doc = self.get_active_document()

            if not doc:
                return {"success": False, "error": "No document available"}

            # Get the current cursor position
            controller = doc.getCurrentController()
            cursor = controller.getViewCursor()

            # Create annotation field
            annotation = doc.createInstance("com.sun.star.text.TextField.Annotation")
            annotation.Content = text
            annotation.Author = author

            # Insert at cursor position
            text_obj = doc.getText()
            text_obj.insertTextContent(cursor, annotation, False)

            logger.info(f"Added comment by {author}: {text[:50]}...")
            return {"success": True, "message": f"Comment added by {author}"}

        except Exception as e:
            logger.error(f"Failed to add comment: {e}")
            return {"success": False, "error": str(e)}

    def _get_document_type(self, doc: Any) -> str:
        """Determine document type"""
        # Try isinstance first if types are available
        if _is_instance(doc, XTextDocument):
            return "writer"
        elif _is_instance(doc, XSpreadsheetDocument):
            return "calc"
        elif _is_instance(doc, XPresentationDocument):
            return "impress"

        # Fallback: check supportsService (works even if types not imported)
        if hasattr(doc, 'supportsService'):
            if doc.supportsService("com.sun.star.text.TextDocument"):
                return "writer"
            elif doc.supportsService("com.sun.star.sheet.SpreadsheetDocument"):
                return "calc"
            elif doc.supportsService("com.sun.star.presentation.PresentationDocument"):
                return "impress"
            elif doc.supportsService("com.sun.star.drawing.DrawingDocument"):
                return "draw"

        # Fallback: check for getText method (Writer documents)
        if hasattr(doc, 'getText'):
            return "writer"

        return "unknown"
    
    def _has_selection(self, doc: Any) -> bool:
        """Check if document has selected content"""
        try:
            if hasattr(doc, 'getCurrentController'):
                controller = doc.getCurrentController()
                if hasattr(controller, 'getSelection'):
                    selection = controller.getSelection()
                    return selection.getCount() > 0
        except:
            pass
        return False

    # =========================================================================
    # Writer navigation, selection, search and Track Changes
    #
    # Conventions (match libreoffice_mcp_server.py):
    #   - paragraph numbers are 1-based and count body-text paragraphs only
    #     (tables are skipped)
    #   - character positions are 0-based offsets into
    #     doc.getText().getString(), paragraphs separated by one "\n";
    #     text of tracked deletions is part of the string
    #   - tracked change indices are 0-based, in doc.getRedlines() order
    # =========================================================================

    # ---- internal helpers ---------------------------------------------------

    def _writer(self):
        """Return the active Writer document or raise ValueError"""
        doc = self.get_active_document()
        if not doc:
            raise ValueError("No document available")
        if self._get_document_type(doc) != "writer":
            raise ValueError(f"Operation requires a Writer document, active document is {self._get_document_type(doc)}")
        return doc

    @staticmethod
    def _fail(e):
        logger.error(f"{type(e).__name__}: {e}")
        return {"success": False, "error": str(e)}

    def _paragraphs(self, doc):
        """List of (paragraph, start_pos) for all body paragraphs"""
        text = doc.getText()
        result = []
        pos = 0
        resync = False
        enum = text.createEnumeration()
        while enum.hasMoreElements():
            el = enum.nextElement()
            if not el.supportsService("com.sun.star.text.Paragraph"):
                resync = True  # table etc.: recompute next start exactly
                continue
            if resync:
                p = self._range_to_pos(doc, el.getStart())
                pos = p if p is not None else pos
                resync = False
            result.append((el, pos))
            pos += len(el.getString()) + 1
        return result

    def _get_para(self, doc, n):
        paras = self._paragraphs(doc)
        if not isinstance(n, int) or n < 1 or n > len(paras):
            raise ValueError(f"Paragraph {n} out of range (1-{len(paras)})")
        return paras[n - 1], paras

    @staticmethod
    def _para_info(n, para, pos):
        s = para.getString()
        info = {"n": n, "text": s, "length": len(s), "char_pos": pos,
                "style": getattr(para, "ParaStyleName", "")}
        try:
            info["outline_level"] = int(para.OutlineLevel)
        except Exception:
            info["outline_level"] = 0
        return info

    def _range_to_pos(self, doc, rng):
        """0-based offset of a body-text range start, None if not in body text"""
        try:
            text = doc.getText()
            c = text.createTextCursorByRange(rng.getStart())
            c.gotoStart(True)
            return len(c.getString())
        except Exception:
            return None

    def _pos_to_cursor(self, doc, pos):
        """Collapsed text cursor at 0-based offset pos"""
        text = doc.getText()
        total = len(text.getString())
        if not isinstance(pos, int) or pos < 0 or pos > total:
            raise ValueError(f"Position {pos} out of range (0-{total})")
        c = text.createTextCursor()
        c.gotoStart(False)
        remaining = pos
        while remaining > 0:
            step = min(remaining, 32767)  # goRight takes a short
            c.goRight(step, False)
            remaining -= step
        return c

    def _para_number_at(self, paras, pos):
        n = 0
        for i, (_, start) in enumerate(paras):
            if start <= pos:
                n = i + 1
            else:
                break
        return n

    def _view_cursor(self, doc):
        return doc.getCurrentController().getViewCursor()

    def _dispatch(self, doc, command, **args):
        helper = self.smgr.createInstanceWithContext("com.sun.star.frame.DispatchHelper", self.ctx)
        frame = doc.getCurrentController().getFrame()
        props = []
        for k, v in args.items():
            pv = PropertyValue()
            pv.Name, pv.Value = k, v
            props.append(pv)
        helper.executeDispatch(frame, command, "", 0, tuple(props))

    def _command_state(self, doc, command):
        """Current State of a toggle command (e.g. .uno:ShowTrackedChanges), None if unknown"""
        from com.sun.star.frame import XStatusListener

        class _Listener(unohelper.Base, XStatusListener):
            state = None
            def statusChanged(self, ev):
                _Listener.state = ev.State
            def disposing(self, ev):
                pass

        try:
            transformer = self.smgr.createInstanceWithContext("com.sun.star.util.URLTransformer", self.ctx)
            url = uno.createUnoStruct("com.sun.star.util.URL")
            url.Complete = command
            _, url = transformer.parseStrict(url)
            disp = doc.getCurrentController().getFrame().queryDispatch(url, "", 0)
            if disp is None:
                return None
            listener = _Listener()
            disp.addStatusListener(listener, url)  # reports the state immediately
            disp.removeStatusListener(listener, url)
            return _Listener.state
        except Exception as e:
            logger.warning(f"Could not query {command}: {e}")
            return None

    def _showing_changes(self, doc):
        # "Show changes" is a view setting in current LibreOffice versions;
        # the document property ShowChanges no longer reflects it.
        state = self._command_state(doc, ".uno:ShowTrackedChanges")
        if isinstance(state, bool):
            return state
        return bool(doc.ShowChanges)

    def _set_showing_changes(self, doc, show):
        show = bool(show)
        if self._showing_changes(doc) != show:
            self._dispatch(doc, ".uno:ShowTrackedChanges", ShowTrackedChanges=show)
        if self._showing_changes(doc) != show:
            doc.ShowChanges = show  # older versions
        return self._showing_changes(doc)

    def _deletions(self, doc):
        """(start_pos, end_pos) of all tracked deletions in the body text"""
        out = []
        try:
            text = doc.getText()
            redlines = doc.getRedlines()
            for i in range(redlines.getCount()):
                rl = redlines.getByIndex(i)
                if rl.RedlineType != "Delete":
                    continue
                try:
                    # RedlineStart/End are not reliably ordered, so build a
                    # cursor over the range and use its normalized offsets
                    c = text.createTextCursorByRange(rl.RedlineStart)
                    c.gotoRange(rl.RedlineEnd, True)
                    a = self._range_to_pos(doc, c.getStart())
                    if a is not None:
                        out.append((a, a + len(c.getString())))
                except Exception:
                    continue  # deletion outside the body text
        except Exception as e:
            logger.warning(f"Could not read redlines: {e}")
        return out

    @staticmethod
    def _in_deletion(pos, length, deletions):
        """True if [pos, pos+length) overlaps a tracked deletion"""
        return any(pos < d_end and d_start < pos + length for d_start, d_end in deletions)

    def _visible_matches(self, doc, query):
        """Matches of query outside tracked deletions, in document order"""
        if not query:
            raise ValueError("Search text must not be empty")
        sd = doc.createSearchDescriptor()
        sd.SearchString = query
        found = doc.findAll(sd)
        deletions = self._deletions(doc)
        matches = []
        for i in range(found.getCount() if found else 0):
            rng = found.getByIndex(i)
            pos = self._range_to_pos(doc, rng)
            if pos is not None and self._in_deletion(pos, len(rng.getString()), deletions):
                continue
            matches.append((rng, pos))
        matches.sort(key=lambda m: (m[1] is None, m[1] or 0))
        return matches

    @staticmethod
    def _track_active(doc):
        try:
            return bool(doc.RecordChanges)
        except Exception:
            return False

    # ---- structure ----------------------------------------------------------

    def get_document_outline(self) -> Dict[str, Any]:
        try:
            doc = self._writer()
            paras = self._paragraphs(doc)
            outline = []
            for i, (p, pos) in enumerate(paras):
                info = self._para_info(i + 1, p, pos)
                if info["outline_level"] > 0:
                    outline.append({"paragraph": i + 1, "level": info["outline_level"],
                                    "text": info["text"], "style": info["style"]})
            return {"success": True, "outline": outline, "count": len(outline),
                    "paragraph_count": len(paras)}
        except Exception as e:
            return self._fail(e)

    def get_paragraph(self, n: int) -> Dict[str, Any]:
        try:
            doc = self._writer()
            (p, pos), paras = self._get_para(doc, n)
            return {"success": True, **self._para_info(n, p, pos), "paragraph_count": len(paras)}
        except Exception as e:
            return self._fail(e)

    def get_paragraphs_range(self, start: int, end: int) -> Dict[str, Any]:
        try:
            doc = self._writer()
            paras = self._paragraphs(doc)
            if start < 1 or end < start or end > len(paras):
                raise ValueError(f"Invalid range {start}-{end} (document has {len(paras)} paragraphs)")
            items = [self._para_info(i + 1, *paras[i]) for i in range(start - 1, end)]
            return {"success": True, "start": start, "end": end, "paragraphs": items,
                    "count": len(items), "paragraph_count": len(paras)}
        except Exception as e:
            return self._fail(e)

    def get_paragraph_count(self) -> Dict[str, Any]:
        try:
            doc = self._writer()
            return {"success": True, "count": len(self._paragraphs(doc))}
        except Exception as e:
            return self._fail(e)

    # ---- cursor -------------------------------------------------------------

    def goto_paragraph(self, n: int) -> Dict[str, Any]:
        try:
            doc = self._writer()
            (p, pos), _ = self._get_para(doc, n)
            self._view_cursor(doc).gotoRange(p.getStart(), False)
            return {"success": True, "paragraph": n, "char_pos": pos, "text": p.getString()[:200]}
        except Exception as e:
            return self._fail(e)

    def goto_position(self, char_pos: int) -> Dict[str, Any]:
        try:
            doc = self._writer()
            c = self._pos_to_cursor(doc, char_pos)
            self._view_cursor(doc).gotoRange(c, False)
            paras = self._paragraphs(doc)
            return {"success": True, "char_pos": char_pos,
                    "paragraph": self._para_number_at(paras, char_pos)}
        except Exception as e:
            return self._fail(e)

    def get_cursor_position(self) -> Dict[str, Any]:
        try:
            doc = self._writer()
            vc = self._view_cursor(doc)
            start = self._range_to_pos(doc, vc.getStart())
            if start is None:
                return {"success": True, "in_body_text": False,
                        "message": "Cursor is not in the main text (table, frame, header, ...)"}
            end = self._range_to_pos(doc, vc.getEnd())
            paras = self._paragraphs(doc)
            n = self._para_number_at(paras, start)
            return {"success": True, "in_body_text": True, "char_pos": start,
                    "paragraph": n, "column": start - paras[n - 1][1] if n else 0,
                    "has_selection": end != start, "selection_end": end,
                    "selected_text": vc.getString() if end != start else ""}
        except Exception as e:
            return self._fail(e)

    def get_context_around_cursor(self, chars: int = 100) -> Dict[str, Any]:
        try:
            doc = self._writer()
            vc = self._view_cursor(doc)
            start = self._range_to_pos(doc, vc.getStart())
            if start is None:
                raise ValueError("Cursor is not in the main text")
            end = self._range_to_pos(doc, vc.getEnd())
            chars = max(0, int(chars))
            full = doc.getText().getString()
            return {"success": True, "char_pos": start,
                    "before": full[max(0, start - chars):start],
                    "selected": full[start:end],
                    "after": full[end:end + chars]}
        except Exception as e:
            return self._fail(e)

    # ---- selection ----------------------------------------------------------

    def select_paragraph(self, n: int) -> Dict[str, Any]:
        try:
            doc = self._writer()
            (p, pos), _ = self._get_para(doc, n)
            vc = self._view_cursor(doc)
            vc.gotoRange(p.getStart(), False)
            vc.gotoRange(p.getEnd(), True)
            s = p.getString()
            return {"success": True, "paragraph": n, "start": pos, "end": pos + len(s),
                    "selected_text": s}
        except Exception as e:
            return self._fail(e)

    def select_text_range(self, start: int, end: int) -> Dict[str, Any]:
        try:
            doc = self._writer()
            if end < start:
                raise ValueError("end must be >= start")
            c_start = self._pos_to_cursor(doc, start)
            c_end = self._pos_to_cursor(doc, end)
            vc = self._view_cursor(doc)
            vc.gotoRange(c_start, False)
            vc.gotoRange(c_end, True)
            return {"success": True, "start": start, "end": end, "selected_text": vc.getString()}
        except Exception as e:
            return self._fail(e)

    def _selected_ranges(self, doc):
        sel = doc.getCurrentController().getSelection()
        if not sel or not hasattr(sel, "getCount") or \
           not sel.supportsService("com.sun.star.text.TextRanges"):
            raise ValueError("Current selection is not text")
        return [sel.getByIndex(i) for i in range(sel.getCount())]

    def delete_selection(self) -> Dict[str, Any]:
        try:
            doc = self._writer()
            ranges = [r for r in self._selected_ranges(doc) if r.getString()]
            if not ranges:
                return {"success": False, "error": "Nothing selected"}
            deleted = []
            for r in ranges:
                deleted.append(r.getString())
                r.setString("")
            return {"success": True, "deleted_text": "".join(deleted),
                    "deleted_chars": sum(len(s) for s in deleted),
                    "track_changes_active": self._track_active(doc)}
        except Exception as e:
            return self._fail(e)

    def replace_selection(self, text: str) -> Dict[str, Any]:
        try:
            doc = self._writer()
            ranges = self._selected_ranges(doc)
            r = ranges[0]
            old = r.getString()
            if not old:
                return {"success": False, "error": "Nothing selected"}
            r.setString(text)
            return {"success": True, "old_text": old, "new_text": text,
                    "track_changes_active": self._track_active(doc)}
        except Exception as e:
            return self._fail(e)

    # ---- search -------------------------------------------------------------

    def find_text(self, query: str) -> Dict[str, Any]:
        try:
            doc = self._writer()
            matches = self._visible_matches(doc, query)
            paras = self._paragraphs(doc)
            full = doc.getText().getString()
            out = []
            for i, (rng, pos) in enumerate(matches):
                m = {"index": i, "text": rng.getString(), "char_pos": pos}
                if pos is not None:
                    m["paragraph"] = self._para_number_at(paras, pos)
                    m["context"] = full[max(0, pos - 30):pos + len(query) + 30]
                out.append(m)
            return {"success": True, "query": query, "matches": out, "count": len(out),
                    "track_changes_active": self._track_active(doc)}
        except Exception as e:
            return self._fail(e)

    def find_and_replace(self, old: str, new: str) -> Dict[str, Any]:
        try:
            doc = self._writer()
            matches = self._visible_matches(doc, old)
            if not matches:
                return {"success": True, "replaced": 0, "message": f"'{old}' not found",
                        "track_changes_active": self._track_active(doc)}
            rng, pos = matches[0]
            rng.setString(new)
            return {"success": True, "replaced": 1, "char_pos": pos,
                    "remaining": len(matches) - 1,
                    "track_changes_active": self._track_active(doc)}
        except Exception as e:
            return self._fail(e)

    def find_and_replace_all(self, old: str, new: str) -> Dict[str, Any]:
        try:
            doc = self._writer()
            matches = self._visible_matches(doc, old)
            for rng, _ in reversed(matches):
                rng.setString(new)
            return {"success": True, "replaced": len(matches),
                    "track_changes_active": self._track_active(doc)}
        except Exception as e:
            return self._fail(e)

    # ---- track changes ------------------------------------------------------

    def get_track_changes_status(self) -> Dict[str, Any]:
        try:
            doc = self._writer()
            return {"success": True, "recording": self._track_active(doc),
                    "showing": self._showing_changes(doc),
                    "pending_count": doc.getRedlines().getCount()}
        except Exception as e:
            return self._fail(e)

    def set_track_changes(self, enabled: bool, show: bool = True) -> Dict[str, Any]:
        try:
            doc = self._writer()
            doc.RecordChanges = bool(enabled)
            showing = self._set_showing_changes(doc, show)
            return {"success": True, "recording": bool(doc.RecordChanges),
                    "showing": showing}
        except Exception as e:
            return self._fail(e)

    def get_tracked_changes(self) -> Dict[str, Any]:
        try:
            doc = self._writer()
            redlines = doc.getRedlines()
            text = doc.getText()
            paras = self._paragraphs(doc)
            changes = []
            for i in range(redlines.getCount()):
                rl = redlines.getByIndex(i)
                ch = {"index": i, "type": rl.RedlineType,
                      "author": rl.RedlineAuthor, "comment": rl.RedlineComment}
                try:
                    dt = rl.RedlineDateTime
                    ch["date"] = f"{dt.Year:04d}-{dt.Month:02d}-{dt.Day:02d} {dt.Hours:02d}:{dt.Minutes:02d}:{dt.Seconds:02d}"
                except Exception:
                    ch["date"] = ""
                try:
                    c = text.createTextCursorByRange(rl.RedlineStart)
                    c.gotoRange(rl.RedlineEnd, True)
                    ch["text"] = c.getString()
                except Exception:
                    ch["text"] = ""
                pos = self._range_to_pos(doc, rl.RedlineStart)
                ch["char_pos"] = pos
                if pos is not None:
                    ch["paragraph"] = self._para_number_at(paras, pos)
                changes.append(ch)
            return {"success": True, "changes": changes, "count": len(changes),
                    "recording": self._track_active(doc)}
        except Exception as e:
            return self._fail(e)

    def _resolve_change(self, index, command):
        doc = self._writer()
        redlines = doc.getRedlines()
        count = redlines.getCount()
        if not isinstance(index, int) or index < 0 or index >= count:
            raise ValueError(f"Change index {index} out of range (0-{count - 1})" if count
                             else "Document has no tracked changes")
        rl = redlines.getByIndex(index)
        info = {"index": index, "type": rl.RedlineType, "author": rl.RedlineAuthor}
        showing = self._showing_changes(doc)
        try:
            self._set_showing_changes(doc, True)  # hidden deletions cannot be selected
            vc = self._view_cursor(doc)
            vc.gotoRange(rl.RedlineStart, False)
            vc.gotoRange(rl.RedlineEnd, True)
            self._dispatch(doc, command)
            vc.collapseToEnd()
        finally:
            self._set_showing_changes(doc, showing)
        after = doc.getRedlines().getCount()
        if after >= count:
            raise RuntimeError("LibreOffice did not resolve the change")
        return {"success": True, **info, "remaining": after}

    def accept_tracked_change(self, index: int) -> Dict[str, Any]:
        try:
            return self._resolve_change(index, ".uno:AcceptTrackedChange")
        except Exception as e:
            return self._fail(e)

    def reject_tracked_change(self, index: int) -> Dict[str, Any]:
        try:
            return self._resolve_change(index, ".uno:RejectTrackedChange")
        except Exception as e:
            return self._fail(e)

    def _resolve_all(self, command, key):
        doc = self._writer()
        before = doc.getRedlines().getCount()
        if before:
            self._dispatch(doc, command)
        after = doc.getRedlines().getCount()
        if after and after >= before:
            raise RuntimeError("LibreOffice did not resolve the changes")
        return {"success": True, key: before - after, "remaining": after}

    def accept_all_changes(self) -> Dict[str, Any]:
        try:
            return self._resolve_all(".uno:AcceptAllTrackedChanges", "accepted")
        except Exception as e:
            return self._fail(e)

    def reject_all_changes(self) -> Dict[str, Any]:
        try:
            return self._resolve_all(".uno:RejectAllTrackedChanges", "rejected")
        except Exception as e:
            return self._fail(e)
