"""Generate original local QA files. No exam content."""
import os
import random
from pathlib import Path

from PIL import Image, ImageDraw
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

os.makedirs('public/papers',exist_ok=True)
for name,count in [('text',4),('rotated',3),('scan',2),('large',80)]:
    pdf=Canvas('public/papers/test-'+name+'.pdf',pagesize=(600,800),invariant=True)
    pdf.setSubject("AnanthuSyntheticFixture")
    for i in range(count):
        if name=='rotated':
            pdf.setPageRotation([90,180,270][i])
            pdf.setCropBox((32,38,568,756))
        if name in ('large','scan'):
            im=Image.new('RGB',(1200,1600),'#fffef6')
            d=ImageDraw.Draw(im)
            d.text((80,65),f'Geometry   /   Practice sheet  {i+1:02d}',fill='#22254a',font_size=46)
            rng=random.Random(i)
            for j in range(12):
                y=200+108*j
                d.line((80,y+88,1120,y+88),fill='#acbacf',width=2)
                d.polygon([(100,y+75),(rng.randrange(150,250),y),(300,y+75)],outline='#37379f',width=4)
                for k in range(60):
                    d.line((340+12*k,y+40,348+12*k,y+rng.randrange(15,65)),fill='#466190',width=2)
            pdf.drawImage(ImageReader(im),0,0,600,800)
        else:
            pdf.bookmarkPage(str(i))
            pdf.addOutlineEntry('Study sheet '+str(i+1),str(i))
            pdf.setFillColorRGB(.22,.23,.80)
            pdf.setFont('Helvetica-Bold',12)
            pdf.drawString(58,715,'ANANTHU STUDY     /     GEOMETRY                                   LAB     0'+str(i+1))
            pdf.setFillColorRGB(.08,.1,.22)
            pdf.setFont('Helvetica-Bold',31)
            pdf.drawString(58,658,['Angles in a triangle','Similar triangles','Area and height','Review exercises'][i])
            pdf.setFont('Helvetica',15)
            pdf.drawString(58,618,'Explore the diagram. Use the tools to mark your reasoning.')
            pdf.setFillColorRGB(.94,.95,1)
            pdf.roundRect(58,354,480,225,12,fill=1,stroke=0)
            pdf.setLineWidth(2);pdf.setStrokeColorRGB(.22,.23,.8)
            pdf.lines([(142,398,276,535),(276,535,451,398),(451,398,142,398)])
            pdf.setFillColorRGB(.08,.1,.22)
            for x,y,t in [(120,390,'A'),(271,547,'B'),(462,390,'C'),(178,410,'45 degrees'),(321,410,'38 degrees')]:pdf.drawString(x,y,t)
            for j,line in enumerate(['Find the missing angle at vertex B.','Explain why the interior angles add up to 180 degrees.','Draw another triangle with the same three angles.']):
                pdf.drawString(58,305-j*75,str(j+1)+'.   '+line)
                pdf.setStrokeColorRGB(.84,.86,.91);pdf.setLineWidth(.8);pdf.line(58,265-j*75,538,265-j*75)
            pdf.setFont('Helvetica',11);pdf.drawString(58,62,'Synthetic study document    /    For workspace testing only')
        pdf.showPage()
    pdf.save()
Path('public/papers/test-broken.pdf').write_bytes(b'%PDF-1.7\ninvalid')
