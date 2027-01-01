package ai.fashionvision.gridprobe

import org.opencv.calib3d.Calib3d
import org.opencv.core.*
import org.opencv.imgproc.Imgproc
import kotlin.math.abs

data class GridScore(val worst:Double) {
    val within get()=worst.isFinite() && worst<=1.0
}
data class Summary(val within:Int,val outside:Int,val refused:Int,val corrected:Int,val worst:Double,
                   val raw:List<GridScore?>)

// Only app-owned grayscale images. OpenCV and camera driver internals are opaque.
internal fun Mat.clearImage() {
    if (!empty()) setTo(Scalar(0.0)).release()
}

/** All OpenCV objects are owned by one analyzer invocation. */
private class Scope {
    private val all=mutableListOf<Mat>()
    fun <T:Mat> keep(m:T):T { all.add(m); return m }
    fun release() {
        try { all.filter { it.type()==CvType.CV_8UC1 }.forEach { it.clearImage() } }
        finally { all.forEach { it.release() } }
    }
}
private inline fun <T> native(block:Scope.()->T):T {
    val owner=Scope()
    try { return owner.block() } finally { owner.release() }
}

object GridMath {
    private val corners=listOf(0,7,63,56)
    private fun ideal(i:Int)=Point((i%8).toDouble(),(i/8).toDouble())
    private fun edge(i:Int)=i%8==0 || i%8==7 || i<8 || i>=56
    private val border=(0..63).filter(::edge)
    private fun pts(p:List<Dot>)=MatOfPoint2f(*p.map{Point(it.x,it.y)}.toTypedArray())

    fun detect(bytes:ByteArray,w:Int,h:Int):List<Dot> = native {
        require(bytes.size==w*h)
        val gray=keep(Mat(h,w,CvType.CV_8UC1))
        gray.put(0,0,bytes)
        val found=keep(MatOfPoint2f())
        val flags=Calib3d.CALIB_CB_ADAPTIVE_THRESH or Calib3d.CALIB_CB_NORMALIZE_IMAGE or Calib3d.CALIB_CB_FAST_CHECK
        if(!Calib3d.findChessboardCorners(gray,Size(8.0,8.0),found,flags)) return@native emptyList()
        Imgproc.cornerSubPix(gray,found,Size(5.0,5.0),Size(-1.0,-1.0),
            TermCriteria(TermCriteria.EPS+TermCriteria.COUNT,30,0.01))
        found.toList().map{Dot(it.x,it.y)}
    }

    // The two independent dots never enter the four-point transform.
    // Inspect every white perimeter cell to handle all eight board orderings.
    fun spanRatio(bytes:ByteArray,w:Int,h:Int,p:List<Dot>):Double? = native {
        require(bytes.size==w*h && p.size==64)
        val gray=keep(Mat(h,w,CvType.CV_8UC1))
        gray.put(0,0,bytes)
        val a=keep(pts(corners.map{p[it]}))
        val b=keep(MatOfPoint2f(*corners.map{
            val q=ideal(it)
            Point((q.x+1)*48,(q.y+1)*48)
        }.toTypedArray()))
        val transform=keep(Imgproc.getPerspectiveTransform(a,b))
        val flat=keep(Mat())
        val side=9*48
        Imgproc.warpPerspective(gray,flat,transform,Size(side.toDouble(),side.toDouble()))
        Imgproc.threshold(flat,flat,0.0,255.0,Imgproc.THRESH_BINARY_INV or Imgproc.THRESH_OTSU)
        val mask=ByteArray(side*side)
        flat.get(0,0,mask)
        val centres=mutableListOf<Dot>()
        for(y in 0..8) for(x in 0..8) {
            if((x+y)%2==0 || (x in 1..7 && y in 1..7)) continue
            val cx=x*48+24
            val cy=y*48+24
            var n=0
            var sx=0
            var sy=0
            var radius2=0
            var clipped=false
            for(j in -18..18) for(i in -18..18) {
                if(mask[(cy+j)*side+cx+i].toInt()==0) continue
                n++
                sx+=i
                sy+=j
                radius2+=i*i+j*j
                if(abs(i)==18 || abs(j)==18) clipped=true
            }
            if(n<15) continue
            if(clipped || n !in 110..320) return@native null
            val dx=sx.toDouble()/n
            val dy=sy.toDouble()/n
            // A filled circle has polar variance / area = 1/(2*pi).
            val spread=(radius2.toDouble()/n-dx*dx-dy*dy)/n
            if(spread !in .14.. .21) return@native null
            centres.add(Dot(cx+dx,cy+dy))
        }
        if(centres.size!=2) return@native null
        centres.first().distance(centres.last())/side
    }

    private class Lens(val k:Mat,val d:Mat)

    private fun Scope.fit(train:List<List<Dot>>,size:Size):Lens {
        require(train.size in 3..4)
        val pattern=keep(MatOfPoint3f(*border.map{val p=ideal(it);Point3(p.x,p.y,0.0)}.toTypedArray()))
        val samples=train.map{v->keep(pts(border.map{v[it]}))}
        val k=keep(Mat())
        val d=keep(Mat())
        val rot=mutableListOf<Mat>()
        val trans=mutableListOf<Mat>()
        try {
            val rms=Calib3d.calibrateCamera(List<Mat>(train.size){pattern},samples,size,k,d,rot,trans,
                Calib3d.CALIB_ZERO_TANGENT_DIST or Calib3d.CALIB_FIX_K3)
            require(rms.isFinite() && Core.checkRange(k) && Core.checkRange(d))
            require(k[0,0][0]>0 && k[1,1][0]>0 && k[0,2][0] in 0.0..size.width &&
                k[1,2][0] in 0.0..size.height)
        } finally { rot.forEach{it.release()}; trans.forEach{it.release()} }
        return Lens(k,d)
    }

    private fun Scope.score(view:List<Dot>,lens:Lens?):GridScore {
        val raw=keep(pts(view))
        val points=if(lens==null) raw else keep(MatOfPoint2f()).also{
            Calib3d.undistortPoints(raw,it,lens.k,lens.d,keep(Mat()),lens.k)
        }
        val xy=points.toArray()
        val a=keep(MatOfPoint2f(*corners.map{xy[it]}.toTypedArray()))
        val b=keep(MatOfPoint2f(*corners.map(::ideal).toTypedArray()))
        val transform=keep(Imgproc.getPerspectiveTransform(a,b))
        require(Core.checkRange(transform) && abs(Core.determinant(transform))>1e-12)
        val flat=keep(MatOfPoint2f())
        Core.perspectiveTransform(points,flat,transform)
        val target=flat.toArray()
        var worst=0.0
        for(i in 0..63) {
            val expected=ideal(i)
            val p=target[i]
            require(p.x.isFinite() && p.y.isFinite())
            if(i in corners) continue
            worst=maxOf(worst,abs(p.y-expected.y))
            if(edge(i)) worst=maxOf(worst,abs(p.x-expected.x))
        }
        for(x in 1..6) worst=maxOf(worst,abs(target[48+x].y-target[8+x].y-5))
        return GridScore(worst*100/7)
    }

    private fun Scope.validatedLens(train:List<List<Dot>>,size:Size):Lens {
        for(i in train.indices) {
            val lens=fit(train.filterIndexed{j,_->j!=i},size)
            require(score(train[i],lens).within)
        }
        return fit(train,size)
    }

    fun study(views:List<List<Dot>>,width:Int,height:Int,active:()->Boolean={true}):Summary {
        require(views.size==5 && views.distinct().size==5)
        require(views.all{v->v.size==64 && v.all{it.x>=0 && it.y>=0 && it.x<width && it.y<height}})
        var within=0
        var outside=0
        var corrected=0
        var worst=0.0
        // Cache each independent uncorrected score once. Never use the held-out
        // score to decide whether its training set needs lens correction.
        val raw=views.map { view ->
            check(active())
            try {
                native { score(view,null) }
            } catch (_:CvException) { null }
              catch (_:IllegalArgumentException) { null }
        }
        for(i in views.indices) {
            check(active())
            try {
                native {
                    val train=views.indices.filter { it!=i }
                    val simple=train.all { requireNotNull(raw[it]).within }
                    val lens=if(simple) null else validatedLens(train.map { views[it] },Size(width.toDouble(),height.toDouble()))
                    val result=if(lens==null) requireNotNull(raw[i]) else score(views[i],lens)
                    if(lens!=null) corrected++
                    if(result.within) within++ else outside++
                    worst=maxOf(worst,result.worst)
                }
            } catch (_:CvException) { /* one refused view */ }
              catch (_:IllegalArgumentException) { /* one refused view */ }
        }
        return Summary(within,outside,5-within-outside,corrected,worst,raw)
    }
}
