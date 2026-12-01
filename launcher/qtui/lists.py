"""Content-first lists with explicit, theme-aware painting in every state."""
from PySide6.QtCore import Qt,QSize,QRect,QRectF,QPointF
from PySide6.QtGui import QFont,QFontMetrics,QIcon,QColor,QPainter,QPen
from PySide6.QtWidgets import QTreeWidget,QStyledItemDelegate,QStyle,QAbstractItemView,QFrame,QHeaderView
from .theme import config_for,preference,text_size,paint_color,effective_accent,surface_opacity,corner,appearance_values

DETAIL_ROLE=Qt.ItemDataRole.UserRole+40
META_ROLE=Qt.ItemDataRole.UserRole+41


class FlatListDelegate(QStyledItemDelegate):
    def fonts(self,selected=False):
        widget=self.parent();font=QFont(widget.font());font.setPixelSize(text_size(widget,14))
        bold=preference(config_for(widget),'bold_text',False)
        font.setWeight(QFont.Weight.DemiBold if (bold or selected) else QFont.Weight.Medium)
        small=QFont(font);small.setPixelSize(text_size(widget,12));small.setWeight(QFont.Weight.DemiBold if bold else QFont.Weight.Normal)
        return font,small

    def sizeHint(self,option,index):
        font,small=self.fonts();detail=index.data(DETAIL_ROLE) if index.column()==0 else None
        height=QFontMetrics(font).height()+24
        if detail:height+=QFontMetrics(small).height()+4
        return QSize(100,max(46,height))

    def paint(self,painter,option,index):
        widget=self.parent();config=config_for(widget);painter.save();painter.setClipRect(option.rect)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        # Native HighlightedText can turn black under a translucent stylesheet.
        selected=bool(option.state & QStyle.StateFlag.State_Selected)
        hovered=bool(option.state & QStyle.StateFlag.State_MouseOver)
        factor=surface_opacity(config);dark=appearance_values(config)['color_mode']=='dark'
        cols=widget.columnCount()
        is_first=index.column()==0;is_last=index.column()==cols-1
        if selected or hovered:
            row_rect=QRectF(option.rect).adjusted(2 if is_first else 0,2,-2 if is_last else 0,-2)
            radius=min(corner(widget,7),row_rect.height()/2)
            if selected:
                tint=QColor(effective_accent(config));tint.setAlphaF((.14 if dark else .11)*factor)
            else:
                tint=QColor(255,255,255) if dark else QColor(0,0,0)
                tint.setAlphaF((.045 if dark else .038)*factor)
            painter.setPen(Qt.PenStyle.NoPen);painter.setBrush(tint)
            if cols==1:
                painter.drawRoundedRect(row_rect,radius,radius)
            else:
                # Span columns seamlessly with rounded outer ends.
                span=QRectF(row_rect)
                if not is_first:span.adjust(-radius,0,0,0)
                if not is_last:span.adjust(0,0,radius,0)
                painter.drawRoundedRect(span,radius,radius)
        elif index.row()<index.model().rowCount(index.parent())-1:
            line=paint_color(widget,'border');line.setAlpha(round((65 if dark else 95)*factor))
            painter.setPen(QPen(line,1))
            left=option.rect.left()+(14 if is_first else 0);right=option.rect.right()-(14 if is_last else 0)
            painter.drawLine(QPointF(left,option.rect.bottom()+.5),QPointF(right,option.rect.bottom()+.5))
        if is_first and (selected or option.state & QStyle.StateFlag.State_HasFocus):
            mark=QColor(effective_accent(config));mark.setAlphaF((.95 if selected else .65)*factor)
            pill_h=min(20.0,max(12.0,option.rect.height()-22.0))
            painter.setPen(Qt.PenStyle.NoPen);painter.setBrush(mark)
            painter.drawRoundedRect(QRectF(option.rect.left()+4.5,option.rect.center().y()-pill_h/2,2.5,pill_h),1.25,1.25)
        rect=option.rect.adjusted(18 if is_first else 12,0,-14,0)
        font,small=self.fonts(selected=selected);detail=index.data(DETAIL_ROLE) if index.column()==0 else None
        meta=str(index.data(META_ROLE) or '') if index.column()==0 else ''
        title=str(index.data(Qt.ItemDataRole.DisplayRole) or '')
        decoration=index.data(Qt.ItemDataRole.DecorationRole)
        if isinstance(decoration,QIcon) and not decoration.isNull():
            size=text_size(widget,24);decoration.paint(painter,rect.left(),rect.center().y()-size//2,size,size);rect.adjust(size+12,0,0,0)
        foreground=paint_color(widget,'text' if option.state & QStyle.StateFlag.State_Enabled else 'disabled',text=True)
        muted=paint_color(widget,'muted',text=True)
        if meta:
            metrics=QFontMetrics(small);width=min(metrics.horizontalAdvance(meta),max(0,rect.width()//3))
            painter.setFont(small);painter.setPen(muted)
            painter.drawText(QRect(rect.right()-width+1,rect.top(),width,rect.height()),Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignVCenter,metrics.elidedText(meta,Qt.TextElideMode.ElideRight,width))
            rect.adjust(0,0,-width-18,0)
        total=QFontMetrics(font).height()+(QFontMetrics(small).height()+4 if detail else 0)
        top=rect.top()+(rect.height()-total)//2
        lines=[(title,font,foreground)]
        if detail:lines.append((str(detail),small,muted))
        for text,current,color in lines:
            metrics=QFontMetrics(current);painter.setFont(current);painter.setPen(color)
            painter.drawText(QRect(rect.left(),top,max(0,rect.width()),metrics.height()),Qt.AlignmentFlag.AlignVCenter,metrics.elidedText(text,Qt.TextElideMode.ElideRight,max(0,rect.width())))
            top+=metrics.height()+4
        painter.restore()


class FlatTreeWidget(QTreeWidget):
    def __init__(self,parent=None):
        super().__init__(parent)
        self.setProperty('listSurface',True)
        self.setFrameShape(QFrame.Shape.NoFrame);self.setRootIsDecorated(False);self.setIndentation(0)
        self.setHeaderHidden(True);self.setUniformRowHeights(False);self.setAlternatingRowColors(False);self.setMouseTracking(True)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setTextElideMode(Qt.TextElideMode.ElideRight);self.setItemDelegate(FlatListDelegate(self))
        self.viewport().setAutoFillBackground(False)

    def entities(self,actions=0):
        self.setColumnCount(1+actions);self.setHeaderHidden(True);self.header().setStretchLastSection(False)
        self.header().setSectionResizeMode(0,QHeaderView.ResizeMode.Stretch)
        for column in range(1,1+actions):self.header().setSectionResizeMode(column,QHeaderView.ResizeMode.Fixed);self.setColumnWidth(column,40)
