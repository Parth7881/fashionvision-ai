package ai.fashionvision.gridprobe

import android.app.Activity
import android.app.Instrumentation
import android.os.Bundle
import org.opencv.android.OpenCVLoader
import kotlin.math.*

/** No camera, no external data. Exercise the detector and fold policy on ARM64. */
class GridCheck:Instrumentation() {
    override fun onCreate(arguments:Bundle?) {super.onCreate(arguments);start()}
    override fun onStart() {
        val out=Bundle()
        try {
            var layouts=0
            runOnMainSync {
                layouts=runCatching { PanelCheck.verify(targetContext) }.getOrDefault(-1)
            }
            out.putInt("panel_states",layouts)
            check(layouts==15)
            check(OpenCVLoader.initLocal())
            StationCheck.inventory(targetContext, out)
            StreamCheck.run(this, out)
            out.putInt("station_rotations", StationCheck.rotations())
            StationSampling.run(out)
            val board=ByteArray(640*480){i->
                val x=i%640-140
                val y=i/640-60
                if(x in 0..359 && y in 0..359 && (x/40+y/40)%2==0) 0 else -1
            }
            val detected=canonical(GridMath.detect(board,640,480))
            check(detected.indices.all{i->detected[i].distance(Dot(179.5+40*(i%8),99.5+40*(i/8)))<0.2})
            out.putInt("corners",detected.size)
            check(GridMath.spanRatio(board,640,480,detected)==null)
            fun mark(x:Int,y:Int,value:Int){
                for(i in -7..7) for(j in -7..7) if(i*i+j*j<=49) board[(y+i)*640+x+j]=value.toByte()
            }
            mark(200,84,0)
            check(GridMath.spanRatio(board,640,480,detected)==null)
            mark(440,396,0)
            val marked=canonical(GridMath.detect(board,640,480))
            val ratio=checkNotNull(GridMath.spanRatio(board,640,480,marked))
            check(abs(ratio-hypot(240.0,312.0)/360)<.003)
            out.putDouble("ratio",ratio)
            mark(440,396,255)
            mark(440,400,0)
            check(checkNotNull(GridMath.spanRatio(board,640,480,marked.reversed()))>ratio+.006)
            mark(280,80,0)
            check(GridMath.spanRatio(board,640,480,marked)==null)
            out.putBoolean("scale_checks",true)
            mark(200,84,255)
            mark(440,400,255)
            mark(280,80,255)
            mark(280,80,0)
            mark(280,400,0)
            val vertical=canonical(GridMath.detect(board,640,480))
            val gap=checkNotNull(GridMath.spanRatio(board,640,480,vertical))
            check(abs(gap-8.0/9)<.003)
            out.putDouble("vertical",gap)
            board.fill(120)
            check(GridMath.detect(board,640,480).isEmpty())
            out.putBoolean("empty_rejected",true)
            val views=poses(0.0)
            val clean=GridMath.study(views,640,480)
            out.putInt("flat",clean.within)
            check(clean.within==5 && clean.corrected==0)
            check(clean.report(List(5){gap}).contains("Gap / width"))
            val warped=GridMath.study(poses(-0.37),640,480)
            out.putInt("distorted",warped.within)
            out.putInt("corrected",warped.corrected)
            check(warped.within==5 && warped.corrected==5)
            check(!warped.report(List(5){gap}).contains("Gap / width"))
            val shifted=views.mapIndexed{i,v-> if(i!=4) v else v.mapIndexed{j,p->
                if(j in 9..14) p.copy(y=p.y+16) else p
            }}
            val bad=GridMath.study(shifted,640,480)
            check(bad.within==0 && bad.outside==1 && bad.refused==4)
            out.putBoolean("fault_rejected",true)
            // Shift a single interior corner by 0.4 pitch before projection.
            // Its raw maximum should be 100 * 0.4 / 7 in any prompt.
            for (slot in 0..4) {
                val s=GridMath.study(poses(0.0,slot),640,480)
                check(s.within==0 && s.outside==1 && s.refused==4 && s.corrected==0)
                check(s.raw.indices.all { j ->
                    val expected=if(j==slot) 40.0/7 else 0.0
                    abs(checkNotNull(s.raw[j]).worst-expected)<.001
                })
                val text=s.report(List(5){gap})
                check(text.contains("5.71%*") && !text.contains("Gap / width"))
                out.putInt("isolated",slot+1)
            }
            finish(Activity.RESULT_OK,out)
        }catch(_:Exception){finish(Activity.RESULT_CANCELED,out)}
    }

    private fun poses(k:Double,fault:Int=-1)=listOf(-24,-12,0,12,24).mapIndexed { i,angle ->
        val a=Math.toRadians(angle.toDouble())
        val b=Math.toRadians(listOf(6,-20,12,23,-5)[i].toDouble())
        List(64) { j->
            val x=j%8-3.5
            val y=j/8-3.5+(if(i==fault && j==27) 0.4 else 0.0)
            val z=14+y*sin(b)-x*sin(a)*cos(b)
            val u=x*cos(a)/z
            val v=(y*cos(b)+x*sin(a)*sin(b))/z
            val factor=710*(1+k*(u*u+v*v))
            Dot(320+u*factor,240+v*factor)
        }
    }
}
