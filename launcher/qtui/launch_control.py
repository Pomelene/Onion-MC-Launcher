"""Homepage split launch action with a continuous silhouette and stable layout."""
from .i18n import tr
from PySide6.QtCore import Qt,QRectF,QPointF
from PySide6.QtGui import QColor,QFont,QFontMetrics,QPainter,QPainterPath,QPen,QLinearGradient
from PySide6.QtWidgets import QWidget,QHBoxLayout
from .motion import MotionButton, motion_enabled
from .theme import config_for,appearance_values,surface_opacity,effective_accent,palette_for,corner,text_size,row_height,preference


class LaunchSegment(MotionButton):
    def __init__(self,parent,quick=False):
        super().__init__('',parent);self.quick=quick
        self.setProperty('role','primary');self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(50 if quick else 282,68)
        self.setAccessibleName(tr('快捷选择实例') if quick else tr('启动游戏'))
        if quick:self.setToolTip(tr('快捷选择实例'))

    def setText(self,text):
        super().setText(text)
        self.setAccessibleName(text.replace('\n','，'));self.setToolTip(text.replace('\n',' · '))

    def paintEvent(self,event):
        config=config_for(self);tokens=palette_for(self);accent=QColor(tokens['accent'])
        if not accent.isValid():accent=QColor('#cebafa')
        ink=QColor(tokens['on_accent'])
        dark_ink=tokens['on_accent']!='#ffffff'
        factor=surface_opacity(config);accent.setAlpha(round(255*factor))
        ink.setAlpha(round(255*(1-appearance_values(config)['text_transparency']/100)))
        if not self.isEnabled():ink.setAlpha(round(ink.alpha()*.38))
        painter=QPainter(self);painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        # Both hit regions paint the same whole outline. Neither half scales its fill.
        radius=corner(self,15)
        full_rect=QRectF(.5-self.x(),.5,self.parentWidget().width()-1,self.height()-1)
        outline=QPainterPath();outline.addRoundedRect(full_rect,radius,radius)
        painter.setClipPath(outline);painter.fillPath(outline,accent)
        sheen=QLinearGradient(0,0,0,self.height())
        sheen.setColorAt(0,QColor(255,255,255,round((46 if not dark_ink else 64)*factor)))
        sheen.setColorAt(.48,QColor(255,255,255,0))
        painter.fillPath(outline,sheen)
        if self.isEnabled() and (self.hover_amount>0 or self.press_amount>0):
            overlay=QColor('#1d1726' if dark_ink else '#ffffff')
            overlay.setAlpha(round(255*(.055*self.hover_amount+.06*self.press_amount)*factor))
            painter.fillRect(self.rect(),overlay)
        rim=QColor('#ffffff' if not dark_ink else '#1d1726');rim.setAlpha(round((40 if not dark_ink else 24)*factor))
        painter.setPen(QPen(rim,1));painter.setBrush(Qt.BrushStyle.NoBrush);painter.drawPath(outline)
        if self.quick:
            separator=QColor(ink);separator.setAlpha(round(36*factor))
            painter.setPen(QPen(separator,1));painter.drawLine(0,18,0,self.height()-18)
        painter.save();center=QRectF(self.rect()).center();scale=1-.015*self.press_amount
        painter.translate(center);painter.scale(scale,scale);painter.translate(-center)
        if self.quick:
            painter.setPen(QPen(ink,1.8,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap,Qt.PenJoinStyle.RoundJoin))
            cy=self.height()/2-1.5*self.hover_amount;cx=self.width()/2
            path=QPainterPath();path.moveTo(cx-5,cy+2.5);path.lineTo(cx,cy-2.5);path.lineTo(cx+5,cy+2.5);painter.drawPath(path)
        else:
            from .widgets import icon
            title,_,subtitle=self.text().partition('\n')
            glyph='plus' if title==tr('安装游戏') else 'rocket'
            signature=(glyph,ink.rgba())
            if getattr(self,'_launch_icon_signature',None)!=signature:
                self._launch_icon_signature=signature;self._launch_icon=icon(glyph,ink)
            painter.save()
            if glyph == 'rocket' and motion_enabled(self):
                t = self.hover_amount
                lift = 3*t - 2*self.press_amount
                if t > .01:
                    painter.setPen(QPen(ink,1.4,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap))
                    tail = QPointF(24+lift,self.height()/2+7-lift)
                    painter.drawLine(tail, tail+QPointF(-5*t,5*t))
                painter.translate(lift, -lift)
            self._launch_icon.paint(painter,20,(self.height()-22)//2,22,22)
            painter.restore()
            x=54;width=self.width()-x-18
            font=QFont(self.font());font.setPixelSize(text_size(self,16));font.setWeight(QFont.Weight.DemiBold)
            title_h=QFontMetrics(font).height()+2
            sub_font=QFont(self.font());sub_font.setPixelSize(text_size(self,12));sub_font.setWeight(QFont.Weight.DemiBold if appearance_values(config)['bold_text'] else QFont.Weight.Normal)
            sub_h=QFontMetrics(sub_font).height()+2
            top = (self.height() - title_h - (sub_h + 2 if subtitle else 0)) / 2
            painter.setFont(font);painter.setPen(ink)
            painter.drawText(QRectF(x,top,width,title_h),Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignVCenter,
                             QFontMetrics(font).elidedText(title,Qt.TextElideMode.ElideRight,width))
            painter.setFont(sub_font)
            detail=QColor(ink);detail.setAlpha(round(ink.alpha()*.80));painter.setPen(detail)
            painter.drawText(QRectF(x,top+title_h+2,width,sub_h),Qt.AlignmentFlag.AlignLeft|Qt.AlignmentFlag.AlignVCenter,
                             QFontMetrics(sub_font).elidedText(subtitle,Qt.TextElideMode.ElideRight,width))
        painter.restore()
        if self.hasFocus():
            focus=QColor(ink);focus.setAlpha(130);painter.setPen(QPen(focus,1,Qt.PenStyle.DashLine))
            painter.setBrush(Qt.BrushStyle.NoBrush);painter.drawRoundedRect(QRectF(4.5,4.5,self.width()-9,self.height()-9),corner(self,11),corner(self,11))


class LaunchControl(QWidget):
    def __init__(self,launch,select):
        super().__init__();self.setObjectName('startPanel');self.setFixedSize(332,68)
        layout=QHBoxLayout(self);layout.setContentsMargins(0,0,0,0);layout.setSpacing(0)
        self.launch=LaunchSegment(self);self.quick=LaunchSegment(self,True)
        self.launch.clicked.connect(lambda:launch());self.quick.clicked.connect(lambda:select())
        layout.addWidget(self.launch);layout.addWidget(self.quick)
