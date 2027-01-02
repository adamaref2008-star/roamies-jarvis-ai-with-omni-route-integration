package dev.skyforge.ai.care;

import dev.skyforge.ai.heart.ParkedSuit;
import dev.skyforge.power.PowerSystem;
import dev.skyforge.registry.ModContent;
import net.minecraft.core.BlockPos;
import net.minecraft.core.particles.ParticleTypes;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.sounds.SoundEvents;
import net.minecraft.sounds.SoundSource;
import net.minecraft.world.InteractionHand;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.ItemInteractionResult;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.player.Player;
import net.minecraft.world.item.ItemStack;
import net.minecraft.world.level.BlockGetter;
import net.minecraft.world.level.Level;
import net.minecraft.world.level.block.Block;
import net.minecraft.world.level.block.state.BlockState;
import net.minecraft.world.level.block.state.StateDefinition;
import net.minecraft.world.level.block.state.properties.IntegerProperty;
import net.minecraft.world.phys.BlockHitResult;
import net.minecraft.world.phys.shapes.CollisionContext;
import net.minecraft.world.phys.shapes.VoxelShape;
import net.neoforged.neoforge.common.Tags;

/** A pad that mends whatever suit stands on it, worn or parked. One iron ingot mends a tenth of one piece. */
public class RepairBay extends net.minecraft.world.level.block.BaseEntityBlock {
   private static final com.mojang.serialization.MapCodec<RepairBay> CODEC = simpleCodec(RepairBay::new);
   private static final int MOST = 32, PACE = 8;
   public static final IntegerProperty IRON = IntegerProperty.create("iron", 0, MOST);
   private static final VoxelShape PAD = box(0, 0, 0, 16, 3, 16);

   public RepairBay(Properties props) {
      super(props);
      registerDefaultState(stateDefinition.any().setValue(IRON, 0));
   }

   @Override
   protected com.mojang.serialization.MapCodec<RepairBay> codec() {
      return CODEC;
   }

   @Override
   protected net.minecraft.world.level.block.RenderShape getRenderShape(BlockState state) {
      return net.minecraft.world.level.block.RenderShape.MODEL;
   }

   @Override
   public net.minecraft.world.level.block.entity.BlockEntity newBlockEntity(BlockPos pos, BlockState state) {
      return new Bay(pos, state);
   }

   /** Only there for the arms and the gauges. It keeps nothing. */
   public static class Bay extends net.minecraft.world.level.block.entity.BlockEntity {
      public final float[] reach = {0.66F, 0.66F, 0.66F, 0.66F}, height = {0.78F, 0.78F, 0.78F, 0.78F};
      public float last, open;
      public long looked;
      public LivingEntity seen;

      public Bay(BlockPos pos, BlockState state) {
         super(Care.BAY_ENTITY.get(), pos, state);
      }
   }

   @Override
   protected void createBlockStateDefinition(StateDefinition.Builder<Block, BlockState> b) {
      b.add(IRON);
   }

   @Override
   protected VoxelShape getShape(BlockState s, BlockGetter l, BlockPos p, CollisionContext c) {
      return PAD;
   }

   @Override
   protected ItemInteractionResult useItemOn(ItemStack held, BlockState state, Level level, BlockPos pos, Player who, InteractionHand hand, BlockHitResult hit) {
      if (!held.is(Tags.Items.INGOTS_IRON)) {
         return ItemInteractionResult.PASS_TO_DEFAULT_BLOCK_INTERACTION;
      }
      int put = Math.min(held.getCount(), MOST - state.getValue(IRON));
      if (put > 0 && !level.isClientSide) {
         held.consume(put, who);
         level.setBlockAndUpdate(pos, state.setValue(IRON, state.getValue(IRON) + put));
         level.playSound(null, pos, SoundEvents.ARMOR_EQUIP_IRON.value(), SoundSource.BLOCKS, 0.8F, 1.2F);
      }
      if (who instanceof ServerPlayer p) {
         PowerSystem.message(p, "Repair bay: " + (state.getValue(IRON) + put) + " of " + MOST + " iron");
      }
      return ItemInteractionResult.sidedSuccess(level.isClientSide);
   }

   @Override
   protected InteractionResult useWithoutItem(BlockState state, Level level, BlockPos pos, Player who, BlockHitResult hit) {
      if (who instanceof ServerPlayer p) {
         PowerSystem.message(p, "Repair bay: " + state.getValue(IRON) + " of " + MOST + " iron. Stand on it in your suit, or park a suit on it");
      }
      return InteractionResult.sidedSuccess(level.isClientSide);
   }

   /** Entities on the pad stand inside its block, so this comes every tick. */
   @Override
   protected void entityInside(BlockState state, Level level, BlockPos pos, Entity who) {
      if (level.getGameTime() % 20 == 0) {
         level.getBlockEntity(pos);                                            // bays from before they had arms grow them now
      }
      if (!(level instanceof ServerLevel in) || level.getGameTime() % PACE != 0 || !who.blockPosition().equals(pos) || !(who instanceof ServerPlayer || who instanceof ParkedSuit)) {
         return;
      }
      LivingEntity e = (LivingEntity)who;
      if (Care.percent(e) >= 100) {
         return;
      }
      state = level.getBlockState(pos);                                        // two suits on one pad share the iron
      int iron = state.getBlock() == this ? state.getValue(IRON) : 0;
      boolean free = who instanceof ServerPlayer p && p.getAbilities().instabuild;
      if (iron == 0 && !free) {
         if (who instanceof ServerPlayer p && level.getGameTime() % (PACE * 5) == 0) {
            PowerSystem.message(p, "The repair bay is out of iron. Right-click it with iron ingots");
         }
         return;
      }
      if (!Care.mend(e)) {
         return;
      }
      if (!free) {
         level.setBlockAndUpdate(pos, state.setValue(IRON, iron - 1));
      }
      var r = in.random;
      double a = r.nextDouble() * Math.PI * 2;
      in.sendParticles(ParticleTypes.ELECTRIC_SPARK, e.getX() + Math.cos(a) * 0.4, e.getY() + 0.3 + r.nextDouble() * 1.4, e.getZ() + Math.sin(a) * 0.4, 7, 0.05, 0.05, 0.05, 0.25);
      level.playSound(null, pos, r.nextInt(3) == 0 ? SoundEvents.SMITHING_TABLE_USE : ModContent.SERVO.get(), SoundSource.BLOCKS, 0.5F, 1.1F + r.nextFloat() * 0.3F);
      if (who instanceof ServerPlayer p) {
         int now = Care.percent(e);
         PowerSystem.message(p, now >= 100 ? "Suit repaired" : "Repairing: " + now + "%");
      }
   }
}
