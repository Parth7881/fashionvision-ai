package ai.fashionvision.gridprobe

import java.util.Locale

// Labels describe prompts in collection order. The camera doesn't verify direction.
private val prompts = listOf("Centre","Left","Right","Up","Down")
private fun percent(value:Double) = String.format(Locale.ROOT,"%.2f%%",value)

fun Summary.report(ratios:List<Double?>):String {
    require(raw.size==5)
    val valid=ratios.count { it!=null && it.isFinite() && it>0 }
    val scale=if(within==5 && corrected==0 && ratios.size==5 && valid==5 &&
        raw.all { it?.within==true })
        "Gap / width "+ratios.joinToString(" ") { String.format(Locale.ROOT,"%.5f",it) }
    else "No scale result. Dot pairs $valid/5."
    val error=if(refused==5) "No valid score" else "Max ${percent(worst)} of grid"
    val readings=prompts.mapIndexed { i,name ->
        val score=raw[i]
        val value=when {
            score==null || !score.worst.isFinite() -> "n/a"
            score.within -> percent(score.worst)
            else -> percent(score.worst)+"*"
        }
        "$name $value"
    }
    return "Within $within/5 · Outside $outside · Refused $refused\nLens fit $corrected/5 · $error\n$scale\n"+
        "Raw by prompt · Stars exceed 1%\n"+readings.chunked(3).joinToString("\n") { it.joinToString("  ") }
}
