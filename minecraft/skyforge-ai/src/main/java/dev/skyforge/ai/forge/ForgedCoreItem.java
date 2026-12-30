package dev.skyforge.ai.forge;

import dev.skyforge.power.CoreItem;
import java.util.List;
import net.minecraft.ChatFormatting;
import net.minecraft.network.chat.Component;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.item.TooltipFlag;

/** One item per tier; which design it is sits on the stack. */
public class ForgedCoreItem extends CoreItem {
   public ForgedCoreItem(int tier, Properties props) {
      super(tier, props);
   }

   @Override
   public Component getName(ItemStack stack) {
      CoreSpec c = Forge.core(stack);
      return Component.literal(c == null ? "Blank Core" : c.name);
   }

   @Override
   public void appendHoverText(ItemStack stack, TooltipContext context, List<Component> lines, TooltipFlag flag) {
      CoreSpec c = Forge.core(stack);
      if (c == null) {
         lines.add(Component.literal("Its design was removed").withStyle(ChatFormatting.GRAY));
         return;
      }
      c.facts().forEach(f -> lines.add(Component.literal(f).withStyle(ChatFormatting.GRAY)));
      c.powers.forEach(p -> lines.add(Component.literal(p.name() + " (" + p.when() + ")").withStyle(ChatFormatting.AQUA)));
      lines.add(Component.literal("Use while wearing a suit to seat it").withStyle(ChatFormatting.DARK_GRAY));
   }
}
