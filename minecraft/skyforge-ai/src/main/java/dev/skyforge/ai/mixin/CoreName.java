package dev.skyforge.ai.mixin;

import dev.skyforge.ai.forge.CoreSpec;
import dev.skyforge.ai.forge.Forge;
import dev.skyforge.deploy.NovaSeedItem;
import net.minecraft.network.chat.Component;
import net.minecraft.world.item.Item;
import net.minecraft.world.item.ItemStack;
import org.spongepowered.asm.mixin.Mixin;

/** A reactor grown round a designed core goes by that core's name. */
@Mixin(NovaSeedItem.class)
public abstract class CoreName extends Item {
   private CoreName(Properties props) {
      super(props);
   }

   @Override
   public Component getName(ItemStack stack) {
      CoreSpec c = Forge.heartOf(stack);
      return c == null ? super.getName(stack) : Component.literal(c.name);
   }
}
